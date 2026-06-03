import anthropic
import structlog
from config import settings

log = structlog.get_logger()


async def generate_message(lead, campaign, template: str = "") -> str:
    """Generate a personalised LinkedIn DM using Claude."""
    if not settings.anthropic_api_key:
        return _render_template(template, lead)

    # Build brand context
    brand_context = ""
    if campaign.brand_dna_id:
        try:
            from database import AsyncSessionLocal
            from models.brand_dna import BrandDNA
            from sqlalchemy import select
            async with AsyncSessionLocal() as db:
                result = await db.execute(select(BrandDNA).where(BrandDNA.id == campaign.brand_dna_id))
                dna = result.scalar_one_or_none()
                if dna:
                    parts = []
                    if dna.core_value_prop:
                        parts.append(f"Value Prop: {dna.core_value_prop}")
                    if dna.messaging_angles:
                        parts.append(f"Messaging: {dna.messaging_angles}")
                    if dna.brand_guidelines:
                        parts.append(f"Tone: {dna.brand_guidelines}")
                    brand_context = "\n".join(parts)
        except Exception:
            pass

    try:
        client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
        response = await client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=300,
            messages=[
                {
                    "role": "user",
                    "content": f"""Write a personalised LinkedIn direct message.

Recipient:
- Name: {lead.first_name or ''} {lead.last_name or ''}
- Headline: {lead.headline or 'Professional'}
- Company: {lead.company or 'their company'}
- Location: {lead.location or ''}

{f'Brand Context:{chr(10)}{brand_context}' if brand_context else ''}

{f'Message template to adapt:{chr(10)}{template}' if template else ''}

Rules:
- Max 120 words
- Sound human and personal, not templated
- Reference something specific about them
- Soft CTA at the end
- No subject line, just the message body

Return ONLY the message text.""",
                }
            ],
        )
        return response.content[0].text.strip()
    except Exception as e:
        log.warning("Message generation failed", error=str(e))
        return _render_template(template, lead)


def _render_template(template: str, lead) -> str:
    return (template
            .replace("{{first_name}}", lead.first_name or "there")
            .replace("{{last_name}}", lead.last_name or "")
            .replace("{{company}}", lead.company or "your company")
            .replace("{{headline}}", lead.headline or "")
            .strip())
