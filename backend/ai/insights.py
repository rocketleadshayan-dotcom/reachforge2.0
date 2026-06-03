import anthropic
import structlog
from config import settings

log = structlog.get_logger()


async def generate_insights(dna) -> str:
    """Generate AI insights from Brand DNA using Claude."""
    if not settings.anthropic_api_key:
        return ""

    parts = []
    if dna.icp_description:
        parts.append(f"ICP Description:\n{dna.icp_description}")
    if dna.core_value_prop:
        parts.append(f"Core Value Proposition:\n{dna.core_value_prop}")
    if dna.messaging_angles:
        parts.append(f"Messaging Angles:\n{dna.messaging_angles}")
    if dna.differentiators:
        parts.append(f"Differentiators:\n{dna.differentiators}")
    if dna.qualification_criteria:
        parts.append(f"Qualification Criteria:\n{dna.qualification_criteria}")
    if dna.competitors:
        parts.append(f"Competitors:\n{dna.competitors}")
    if dna.industry:
        parts.append(f"Industry: {dna.industry}")
    if dna.customer_mindset:
        parts.append(f"Customer Mindset:\n{dna.customer_mindset}")
    if dna.brand_guidelines:
        parts.append(f"Brand Guidelines:\n{dna.brand_guidelines}")
    if dna.personalization_approach:
        parts.append(f"Personalization Approach:\n{dna.personalization_approach}")
    if dna.scraped_website_content:
        parts.append(f"Website Content (excerpt):\n{dna.scraped_website_content[:3000]}")

    if not parts:
        return ""

    content = "\n\n".join(parts)

    try:
        client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
        response = await client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=700,
            messages=[
                {
                    "role": "user",
                    "content": f"""Analyze this Brand DNA and produce a structured LinkedIn outreach intelligence summary.

{content}

Return ONLY this markdown structure (no extra commentary):

**Target Audience** — [who to reach: role, company size, situation in 2-3 sentences]

**Key Message** — [the one core thing that must come through in every outreach in 2 sentences]

**Top Differentiators** — [3 bullet points: what makes this stand out]

**Outreach Tone** — [how messages should feel, what language/phrases to use or avoid in 2 sentences]

Be specific and actionable. No generic advice.""",
                }
            ],
        )
        return response.content[0].text.strip()
    except Exception as e:
        log.warning("AI insights generation failed", error=str(e))
        return ""
