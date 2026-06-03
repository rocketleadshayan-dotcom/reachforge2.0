"""
Campaign execution engine.
Runs every 5 minutes via APScheduler.
For each active campaign, processes pending leads through their workflow steps.
"""
import json
import asyncio
from datetime import datetime, timedelta
import structlog
from sqlalchemy import select
from sqlalchemy.orm import selectinload

log = structlog.get_logger()


def _build_graph(workflow: dict) -> dict:
    """Build adjacency map: node_id → list of target node_ids."""
    graph = {}
    nodes = {n["id"]: n for n in workflow.get("nodes", [])}
    for edge in workflow.get("edges", []):
        src = edge["source"]
        tgt = edge["target"]
        if src not in graph:
            graph[src] = []
        graph[src].append(tgt)
    return graph, nodes


def _get_start_node(nodes: dict) -> str | None:
    for nid, node in nodes.items():
        if node.get("type") == "startNode":
            return nid
    # If no explicit start, take the first node
    return next(iter(nodes), None)


def _next_node(graph: dict, current_id: str) -> str | None:
    targets = graph.get(current_id, [])
    return targets[0] if targets else None


async def run_campaigns():
    """Main entry point called by APScheduler."""
    from database import AsyncSessionLocal
    from models.campaign import Campaign
    from models.lead import CampaignLead
    from models.account import LinkedInAccount
    from models.activity import Activity

    async with AsyncSessionLocal() as db:
        # Get all active campaigns
        result = await db.execute(
            select(Campaign).where(Campaign.status == "active", Campaign.is_running == False)
        )
        campaigns = result.scalars().all()

        for campaign in campaigns:
            try:
                await _process_campaign(db, campaign)
            except Exception as e:
                log.error("Campaign processing error", campaign_id=campaign.id, error=str(e))


async def _process_campaign(db, campaign):
    from models.lead import CampaignLead, Lead
    from models.account import LinkedInAccount
    from models.activity import Activity
    import services.linkedin_browser as browser

    # Get the LinkedIn account for this campaign
    account = None
    if campaign.account_id:
        account = await db.get(LinkedInAccount, campaign.account_id)
    if not account or account.status != "connected":
        log.warning("Campaign skipped — no connected account", campaign_id=campaign.id)
        return

    try:
        workflow = json.loads(campaign.workflow or "{}")
    except Exception:
        return

    if not workflow.get("nodes"):
        return

    graph, nodes = _build_graph(workflow)

    # Get leads that are due for action
    now = datetime.utcnow()
    result = await db.execute(
        select(CampaignLead)
        .options(selectinload(CampaignLead.lead))
        .where(
            CampaignLead.campaign_id == campaign.id,
            CampaignLead.status.in_(["pending", "in_progress"]),
            (CampaignLead.next_action_at == None) | (CampaignLead.next_action_at <= now),
        )
        .limit(campaign.daily_limit)
    )
    camp_leads = result.scalars().all()

    # Check daily limits
    today = now.date().isoformat()
    if account.last_reset_date != today:
        account.connections_sent_today = 0
        account.messages_sent_today = 0
        account.last_reset_date = today

    for cl in camp_leads:
        if account.connections_sent_today >= account.daily_connection_limit:
            break
        if account.messages_sent_today >= account.daily_message_limit:
            break

        await _execute_lead_step(db, campaign, cl, account, nodes, graph, browser)

    await db.commit()


async def _execute_lead_step(db, campaign, cl, account, nodes, graph, browser):
    from models.activity import Activity

    lead = cl.lead

    # Determine current node
    if not cl.current_node_id:
        # Find start node
        start = next((nid for nid, n in nodes.items() if n.get("type") == "startNode"), None)
        if not start:
            start = next(iter(nodes), None)
        cl.current_node_id = start
        cl.status = "in_progress"

    node = nodes.get(cl.current_node_id)
    if not node:
        cl.status = "completed"
        return

    node_type = node.get("type", "")
    node_data = node.get("data", {})

    proxy_kwargs = {
        "proxy_host": account.proxy_host,
        "proxy_port": account.proxy_port,
        "proxy_username": account.proxy_username,
        "proxy_password": account.proxy_password,
    }

    activity_type = None
    activity_status = "success"
    activity_error = None
    advance = True

    try:
        if node_type == "startNode":
            pass  # Just advance

        elif node_type == "viewProfileNode":
            result = await browser.view_profile(lead.linkedin_url, account.li_at_cookie, **proxy_kwargs)
            activity_type = "profile_view"
            if not result["success"]:
                activity_status = "failed"
                activity_error = result.get("error")

        elif node_type == "sendConnectionNode":
            note_template = node_data.get("note", "")
            note = _render_template(note_template, lead)
            result = await browser.send_connection_request(
                lead.linkedin_url, note or None, account.li_at_cookie, **proxy_kwargs
            )
            activity_type = "connection_sent"
            if result["success"]:
                account.connections_sent_today += 1
            else:
                activity_status = "failed"
                activity_error = result.get("error")

        elif node_type == "delayNode":
            days = int(node_data.get("days", 1))
            hours = int(node_data.get("hours", 0))
            cl.next_action_at = datetime.utcnow() + timedelta(days=days, hours=hours)
            # advance to next node but don't execute it yet
            nxt = _next_node(graph, cl.current_node_id)
            cl.current_node_id = nxt
            cl.last_activity_at = datetime.utcnow()
            return  # Don't advance again

        elif node_type == "checkAcceptedNode":
            result = await browser.check_connection_accepted(
                lead.linkedin_url, account.li_at_cookie, **proxy_kwargs
            )
            activity_type = "connection_accepted"
            timeout_days = int(node_data.get("timeout_days", 7))
            if result.get("accepted"):
                cl.connected_at = datetime.utcnow()
                cl.status = "connected"
                # Find the "accepted" branch edge (first edge from this node)
            else:
                # Check if we've waited long enough
                if cl.last_activity_at:
                    elapsed = (datetime.utcnow() - cl.last_activity_at).days
                    if elapsed < timeout_days:
                        cl.next_action_at = datetime.utcnow() + timedelta(hours=24)
                        advance = False
                    else:
                        cl.status = "failed"
                        cl.error_message = "Connection request not accepted within timeout"
                        return
                else:
                    cl.next_action_at = datetime.utcnow() + timedelta(hours=24)
                    advance = False

        elif node_type == "sendDMNode":
            from ai.message_gen import generate_message
            template = node_data.get("template", "")
            if not template:
                template = "Hi {{first_name}}, great to connect!"

            # Try AI generation first
            try:
                message = await generate_message(lead, campaign, template)
            except Exception:
                message = _render_template(template, lead)

            result = await browser.send_message(
                lead.linkedin_url, message, account.li_at_cookie, **proxy_kwargs
            )
            activity_type = "dm_sent"
            if result["success"]:
                account.messages_sent_today += 1
                # Log the message
                from models.activity import Message
                msg = Message(
                    campaign_id=campaign.id,
                    lead_id=lead.id,
                    account_id=account.id,
                    direction="outbound",
                    content=message,
                )
                db.add(msg)
            else:
                activity_status = "failed"
                activity_error = result.get("error")

        elif node_type == "endNode":
            cl.status = "completed"
            cl.last_activity_at = datetime.utcnow()
            return

        else:
            pass  # Unknown node type, skip

        # Log activity
        if activity_type:
            act = Activity(
                campaign_id=campaign.id,
                lead_id=lead.id,
                account_id=account.id,
                type=activity_type,
                status=activity_status,
                error=activity_error,
            )
            db.add(act)

        # Advance to next node
        if advance:
            nxt = _next_node(graph, cl.current_node_id)
            cl.current_node_id = nxt
            if not nxt:
                cl.status = "completed"

        cl.last_activity_at = datetime.utcnow()

    except Exception as e:
        log.error("Lead step execution failed", lead_id=lead.id, node_type=node_type, error=str(e))
        cl.error_message = str(e)


def _render_template(template: str, lead) -> str:
    return (template
            .replace("{{first_name}}", lead.first_name or "there")
            .replace("{{last_name}}", lead.last_name or "")
            .replace("{{company}}", lead.company or "your company")
            .replace("{{headline}}", lead.headline or "")
            .strip())
