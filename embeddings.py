
from sentence_transformers import SentenceTransformer


model = SentenceTransformer(
    "all-MiniLM-L6-v2",
    device="cpu"
)


def generate_embeddings(texts):

    embeddings = model.encode(
        texts,
        convert_to_numpy=True,
        normalize_embeddings=True
    )

    return embeddings


if __name__ == "__main__":

    texts = [
        "Artificial intelligence is transforming technology.",
        "Machine learning is a subset of artificial intelligence."
    ]

    embeddings = generate_embeddings(texts)

    print("Embedding shape:", embeddings.shape)
    print("Data type:", embeddings.dtype)
    print("First 10 values:", embeddings[0][:10])
