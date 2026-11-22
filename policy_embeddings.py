
from sentence_transformers import SentenceTransformer
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os

from policy_loader import load_policies

# Load database settings from .env
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

engine = create_engine(DATABASE_URL)

# Load the embedding model
model = SentenceTransformer("all-MiniLM-L6-v2")


def generate_policy_embeddings():
    policies = load_policies()
    saved_count = 0

    with engine.begin() as connection:
        # Clear old embeddings so rerunning this script
        # doesn't create duplicate policy sections.
        connection.execute(
            text("DELETE FROM policy_embeddings")
        )

        for policy_name, content in policies.items():
            sections = content.split("\n## ")

            for section in sections:
                section = section.strip()

                if not section:
                    continue

                embedding = model.encode(section).tolist()
                embedding_string = "[" + ",".join(
                    str(value) for value in embedding
                ) + "]"

                connection.execute(
                    text("""
                        INSERT INTO policy_embeddings
                        (policy_name, section_text, embedding)
                        VALUES (:policy_name, :section_text, CAST(:embedding AS vector))
                    """),
                    {
                        "policy_name": policy_name,
                        "section_text": section,
                        "embedding": embedding_string
                    }
                )

                saved_count += 1

    print(f"Policy sections saved to PostgreSQL: {saved_count}")
    print("Embedding dimensions:", model.get_sentence_embedding_dimension())


if __name__ == "__main__":
    generate_policy_embeddings()
