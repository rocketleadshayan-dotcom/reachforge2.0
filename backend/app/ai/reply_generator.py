from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate
from app.config import settings
from app.ai.vector_store import VectorStore


class ReplyGenerator:
    def __init__(self):
        self.llm = ChatAnthropic(
            model="claude-sonnet-4-6",
            temperature=0.6,
            api_key=settings.anthropic_api_key,
        )
        self.vector_store = VectorStore()

    async def generate(self, history: list[tuple], prospect, dna, campaign) -> str:
        context_chunks = await self.vector_store.search(
            collection=dna.vector_collection_id or f"dna_{dna.id}",
            query=history[-1][1] if history else "",
            limit=3,
        )
        dna_context = "\n\n".join(context_chunks)

        conversation_text = "\n".join([
            f"{'You' if sender == 'ai' else 'Prospect'}: {body}"
            for sender, body in history
        ])

        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are continuing a LinkedIn conversation on behalf of a company.
Your job is to reply naturally to the prospect's latest message.

Rules:
- Keep it under 100 words
- Sound like a real human, not a bot
- Move toward the goal without being pushy
- Use brand context where relevant but don't force it

Brand Context: {dna_context}
Goal: {goal}
CTA: {cta_text}
Booking Link: {booking_link}"""),
            ("human", """Conversation so far:
{conversation}

Write only the reply text.""")
        ])

        chain = prompt | self.llm
        response = await chain.ainvoke({
            "dna_context": dna_context,
            "goal": campaign.goal,
            "cta_text": campaign.cta_text or "",
            "booking_link": campaign.booking_link or "",
            "conversation": conversation_text,
        })

        return response.content.strip()
