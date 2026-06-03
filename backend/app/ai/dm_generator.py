from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate
from app.config import settings
from app.ai.vector_store import VectorStore


class DMGenerator:
    def __init__(self):
        self.llm = ChatAnthropic(
            model="claude-sonnet-4-6",
            temperature=0.7,
            api_key=settings.anthropic_api_key,
        )
        self.vector_store = VectorStore()

    async def generate(self, prospect, dna, campaign) -> str:
        query = f"{prospect.headline} {prospect.company} {prospect.location}"
        context_chunks = await self.vector_store.search(
            collection=dna.vector_collection_id or f"dna_{dna.id}",
            query=query,
            limit=5,
        )
        dna_context = "\n\n".join(context_chunks)

        example_block = ""
        if campaign.example_messages:
            examples = "\n---\n".join(campaign.example_messages[:3])
            example_block = f"\n\nExample messages to emulate in style (not content):\n{examples}"

        prompt = ChatPromptTemplate.from_messages([
            ("system", """You write highly personalized LinkedIn DMs for B2B outreach.
Write a single message that:
- Feels genuinely personal and references specific things about them
- Is concise (under 150 words)
- Has a clear but soft call-to-action
- Sounds human, not templated
- Matches the brand voice and messaging angles below

Brand Context:
{dna_context}

Goal: {goal}
CTA: {cta_text}
Booking Link: {booking_link}
{example_block}"""),
            ("human", """Write a DM for:
Name: {first_name} {last_name}
Headline: {headline}
Company: {company}
Location: {location}

Return only the message text, nothing else.""")
        ])

        chain = prompt | self.llm
        response = await chain.ainvoke({
            "dna_context": dna_context,
            "goal": campaign.goal,
            "cta_text": campaign.cta_text or "Would love to connect",
            "booking_link": campaign.booking_link or "",
            "example_block": example_block,
            "first_name": prospect.first_name or "",
            "last_name": prospect.last_name or "",
            "headline": prospect.headline or "",
            "company": prospect.company or "",
            "location": prospect.location or "",
        })

        return response.content.strip()
