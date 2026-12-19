
from sentence_transformers import SentenceTransformer
from similarity import cosine_similarity


model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")

query = "How many stages are there in quality control?"

sentences = [
    "The display dimensions are 218 mm by 136 mm.",
    "The QC workflow consists of five steps.",
    "Cricket is a popular sport."
]

query_embedding = model.encode(query)

sentence_embeddings = model.encode(sentences)

for sentence, embedding in zip(sentences, sentence_embeddings):

    score = cosine_similarity(query_embedding, embedding)

    print("Sentence:", sentence)
    print(f"Similarity score: {score:.4f}")
    print("-" * 50)
