import uuid
import io
from pathlib import Path
from sqlalchemy import select
from app.models.brand_dna import BrandDNA, BrandDNADocument
from app.ai.dna_processor import DNAProcessor
from app.ai.vector_store import VectorStore
import httpx
import structlog

log = structlog.get_logger()


class BrandDNAService:
    def __init__(self, db):
        self.db = db
        self.processor = DNAProcessor()
        self.vector_store = VectorStore()

    async def process_dna(self, dna_id: str):
        from app.database import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(BrandDNA).where(BrandDNA.id == uuid.UUID(dna_id)))
            dna = result.scalar_one_or_none()
            if not dna:
                return

            dna.processing_status = "processing"
            await db.commit()

            try:
                # Scrape website if URL provided
                if dna.website_url:
                    content = await self._scrape_website(dna.website_url)
                    if content:
                        dna.scraped_website_content = content

                # Get documents
                doc_result = await db.execute(
                    select(BrandDNADocument).where(BrandDNADocument.brand_dna_id == dna.id)
                )
                documents = doc_result.scalars().all()
                doc_data = [{"filename": d.filename, "content": ""} for d in documents]

                collection = await self.processor.process(dna, doc_data)
                dna.vector_collection_id = collection

                insights = await self._generate_insights(dna)
                if insights:
                    dna.ai_insights = insights

                dna.processing_status = "ready"
            except Exception as e:
                log.error("DNA processing failed", dna_id=dna_id, error=str(e))
                dna.processing_status = "error"
                dna.processing_error = str(e)

            await db.commit()

    async def _scrape_website(self, url: str) -> str:
        try:
            async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
                resp = await client.get(url)
                from bs4 import BeautifulSoup
                soup = BeautifulSoup(resp.text, "lxml")
                for tag in soup(["script", "style", "nav", "footer", "header"]):
                    tag.decompose()
                text = soup.get_text(separator=" ", strip=True)
                return text[:8000]
        except Exception as e:
            log.warning("Website scrape failed", url=url, error=str(e))
            return ""

    async def _generate_insights(self, dna: BrandDNA) -> str:
        from app.config import settings as cfg
        if not cfg.anthropic_api_key:
            return ""

        parts = []
        if dna.icp_description:
            parts.append(f"ICP Description: {dna.icp_description}")
        if dna.core_value_prop:
            parts.append(f"Core Value Proposition: {dna.core_value_prop}")
        if dna.messaging_angles:
            parts.append(f"Messaging Angles: {dna.messaging_angles}")
        if dna.differentiators:
            parts.append(f"Differentiators: {dna.differentiators}")
        if dna.qualification_criteria:
            parts.append(f"Qualification Criteria: {dna.qualification_criteria}")
        if dna.competitors:
            parts.append(f"Competitors: {dna.competitors}")
        if dna.industry:
            parts.append(f"Industry: {dna.industry}")
        if dna.customer_mindset:
            parts.append(f"Customer Mindset: {dna.customer_mindset}")
        if dna.brand_guidelines:
            parts.append(f"Brand Guidelines: {dna.brand_guidelines}")
        if dna.personalization_approach:
            parts.append(f"Personalization Approach: {dna.personalization_approach}")
        if dna.scraped_website_content:
            parts.append(f"Website Content (excerpt): {dna.scraped_website_content[:3000]}")

        if not parts:
            return ""

        content = "\n\n".join(parts)

        try:
            from langchain_anthropic import ChatAnthropic
            from langchain_core.messages import SystemMessage, HumanMessage

            llm = ChatAnthropic(
                model="claude-haiku-4-5-20251001",
                temperature=0.3,
                api_key=cfg.anthropic_api_key,
                max_tokens=600,
            )

            messages = [
                SystemMessage(content="You analyze brand positioning data and extract LinkedIn outreach intelligence. Be concise and actionable."),
                HumanMessage(content=f"""Analyze this Brand DNA and produce a structured AI insights summary for LinkedIn outreach.

{content}

Return a markdown-formatted summary with these four sections:
**Target Audience** — Who to reach (role, company size, situation)
**Key Message** — The one core thing that should come through in every outreach
**Differentiators** — What makes this stand out vs competitors
**Outreach Tone** — How messages should feel and what language to avoid

Keep each section to 2-3 sentences. Be specific and actionable, not generic."""),
            ]

            response = await llm.ainvoke(messages)
            return response.content.strip()
        except Exception as e:
            log.warning("AI insights generation failed", error=str(e))
            return ""

    async def upload_document(self, dna: BrandDNA, file) -> BrandDNADocument:
        import asyncio
        from app.config import settings
        import boto3
        from botocore.exceptions import ClientError

        content = await file.read()
        filename = file.filename or "document.pdf"
        key = f"dna/{dna.id}/{uuid.uuid4()}_{filename}"

        def _upload():
            s3 = boto3.client(
                "s3",
                endpoint_url=f"http{'s' if settings.minio_use_ssl else ''}://{settings.minio_endpoint}",
                aws_access_key_id=settings.minio_root_user,
                aws_secret_access_key=settings.minio_root_password,
            )
            try:
                s3.head_bucket(Bucket=settings.minio_bucket)
            except ClientError:
                s3.create_bucket(Bucket=settings.minio_bucket)
            s3.upload_fileobj(io.BytesIO(content), settings.minio_bucket, key)

        await asyncio.to_thread(_upload)

        doc = BrandDNADocument(
            brand_dna_id=dna.id,
            filename=filename,
            file_path=key,
            file_type=file.content_type or "application/pdf",
        )
        self.db.add(doc)
        await self.db.commit()
        await self.db.refresh(doc)
        return doc

    async def vectorize_document(self, doc_id: str):
        import asyncio
        from app.database import AsyncSessionLocal
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(BrandDNADocument).where(BrandDNADocument.id == uuid.UUID(doc_id)))
            doc = result.scalar_one_or_none()
            if not doc:
                return
            dna = await db.get(BrandDNA, doc.brand_dna_id)
            if not dna:
                return

            from app.config import settings
            import boto3

            def _read_minio():
                s3 = boto3.client(
                    "s3",
                    endpoint_url=f"http{'s' if settings.minio_use_ssl else ''}://{settings.minio_endpoint}",
                    aws_access_key_id=settings.minio_root_user,
                    aws_secret_access_key=settings.minio_root_password,
                )
                obj = s3.get_object(Bucket=settings.minio_bucket, Key=doc.file_path)
                return obj["Body"].read()

            try:
                content_bytes = await asyncio.to_thread(_read_minio)
                text = self._extract_text(content_bytes, doc.file_type)
                if not text.strip():
                    log.warning("PDF has no extractable text", doc_id=doc_id)
                    return

                collection = dna.vector_collection_id or f"dna_{dna.id}"
                from langchain_text_splitters import RecursiveCharacterTextSplitter
                splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
                chunks = splitter.split_text(text)
                vector_ids = await self.vector_store.upsert_texts(
                    collection,
                    chunks,
                    [{"source": doc.filename, "doc_id": str(doc.id)} for _ in chunks],
                )
                doc.vector_ids = vector_ids
                await db.commit()
                log.info("Document vectorized", doc_id=doc_id, chunks=len(chunks))
            except Exception as e:
                log.error("Document vectorization failed", doc_id=doc_id, error=str(e))

    def _extract_text(self, content: bytes, content_type: str) -> str:
        if "pdf" in content_type:
            try:
                import io as _io
                from pdfminer.high_level import extract_text_to_fp
                out = _io.StringIO()
                extract_text_to_fp(_io.BytesIO(content), out)
                return out.getvalue()
            except Exception:
                return content.decode("utf-8", errors="ignore")
        return content.decode("utf-8", errors="ignore")

    async def delete_document(self, doc: BrandDNADocument):
        from app.config import settings
        import boto3
        s3 = boto3.client(
            "s3",
            endpoint_url=f"http{'s' if settings.minio_use_ssl else ''}://{settings.minio_endpoint}",
            aws_access_key_id=settings.minio_root_user,
            aws_secret_access_key=settings.minio_root_password,
        )
        try:
            s3.delete_object(Bucket=settings.minio_bucket, Key=doc.file_path)
        except Exception:
            pass

        if doc.vector_ids:
            collection = f"dna_{doc.brand_dna_id}"
            try:
                from qdrant_client.models import PointIdsList
                self.vector_store.client.delete(
                    collection_name=collection,
                    points_selector=PointIdsList(points=doc.vector_ids),
                )
            except Exception:
                pass

        await self.db.delete(doc)
        await self.db.commit()
