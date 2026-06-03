from langchain_anthropic import ChatAnthropic
from langchain_core.prompts import ChatPromptTemplate
from app.config import settings
import json


class QualificationEngine:
    def __init__(self):
        self.llm = ChatAnthropic(
            model="claude-haiku-4-5-20251001",
            temperature=0,
            api_key=settings.anthropic_api_key,
        )

    async def qualify(self, profile: dict, dna) -> tuple[float, str]:
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a lead qualification expert. Score this LinkedIn profile against the ICP criteria.
Return a JSON object with:
- score: float 0.0 to 1.0 (how well they match)
- reason: string (1-2 sentence explanation)

ICP Description: {icp_description}
Qualification Criteria: {qualification_criteria}
Industry Focus: {industry}"""),
            ("human", """Profile:
Name: {name}
Headline: {headline}
Company: {company}
Location: {location}
Additional: {profile_data}

Return only valid JSON.""")
        ])

        chain = prompt | self.llm

        try:
            response = await chain.ainvoke({
                "icp_description": dna.icp_description or "",
                "qualification_criteria": dna.qualification_criteria or "",
                "industry": dna.industry or "",
                "name": f"{profile.get('first_name', '')} {profile.get('last_name', '')}",
                "headline": profile.get("headline", ""),
                "company": profile.get("company", ""),
                "location": profile.get("location", ""),
                "profile_data": json.dumps(profile.get("profile_data", {}))[:500],
            })

            result = json.loads(response.content)
            return float(result.get("score", 0)), result.get("reason", "")
        except Exception:
            return 0.0, "Qualification failed"
