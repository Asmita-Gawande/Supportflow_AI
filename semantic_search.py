
from sentence_transformers import SentenceTransformer
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
engine = create_engine(DATABASE_URL)

model = SentenceTransformer("all-MiniLM-L6-v2")


def search_similar_policies(query, limit=3):
    query_embedding = model.encode(query).tolist()

    embedding_string = "[" + ",".join(
        str(value) for value in query_embedding
    ) + "]"

    with engine.connect() as connection:
        results = connection.execute(
            text("""
                SELECT
                    policy_name,
                    section_text,
                    embedding <=> CAST(:embedding AS vector) AS distance
                FROM policy_embeddings
                ORDER BY embedding <=> CAST(:embedding AS vector)
                LIMIT :limit
            """),
            {
                "embedding": embedding_string,
                "limit": limit
            }
        ).mappings().all()

    return [
        {
            "policy": row["policy_name"],
            "section": row["section_text"],
            "distance": round(float(row["distance"]), 4)
        }
        for row in results
    ]


if __name__ == "__main__":
    query = "My refund has not arrived"
    results = search_similar_policies(query)

    for result in results:
        print("\nPolicy:", result["policy"])
        print("Distance:", result["distance"])
        print("Section:", result["section"][:250])
