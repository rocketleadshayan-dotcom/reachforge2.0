from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.ai.vector_store import VectorStore


class DNAProcessor:
    def __init__(self):
        self.vector_store = VectorStore()
        self.splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)

    async def process(self, dna, documents: list[dict] = None) -> str:
        collection = f"dna_{dna.id}"

        texts = []
        metadata_list = []

        # Structured DNA fields
        fields = {
            "ICP Description": dna.icp_description,
            "Qualification Criteria": dna.qualification_criteria,
            "Messaging Angles": dna.messaging_angles,
            "Personalization Approach": dna.personalization_approach,
            "Core Value Proposition": dna.core_value_prop,
            "Industry": dna.industry,
            "Customer Mindset": dna.customer_mindset,
            "Competitors": dna.competitors,
            "Differentiators": dna.differentiators,
            "Brand Guidelines": dna.brand_guidelines,
            "Website Content": dna.scraped_website_content,
        }

        for field_name, content in fields.items():
            if content:
                chunks = self.splitter.split_text(content)
                for chunk in chunks:
                    texts.append(f"[{field_name}]\n{chunk}")
                    metadata_list.append({"source": field_name, "dna_id": str(dna.id)})

        # Document content
        if documents:
            for doc in documents:
                if doc.get("content"):
                    chunks = self.splitter.split_text(doc["content"])
                    for chunk in chunks:
                        texts.append(chunk)
                        metadata_list.append({"source": doc.get("filename", "document"), "dna_id": str(dna.id)})

        if texts:
            await self.vector_store.upsert_texts(collection, texts, metadata_list)

        return collection
