
import numpy as np


def cosine_similarity(vector_a, vector_b):

    dot_product = np.dot(vector_a, vector_b)

    magnitude_a = np.linalg.norm(vector_a)
    magnitude_b = np.linalg.norm(vector_b)

    if magnitude_a == 0 or magnitude_b == 0:
        raise ValueError("Cosine similarity requires nonzero vectors")

    similarity = dot_product / (magnitude_a * magnitude_b)

    return similarity


if __name__ == "__main__":

    vector_a = np.array([1, 2, 3])
    vector_b = np.array([2, 4, 6])

    score = cosine_similarity(vector_a, vector_b)

    print("Vector A:", vector_a)
    print("Vector B:", vector_b)
    print(f"Cosine similarity: {score:.4f}")
