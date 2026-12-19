import os
import re
from concurrent.futures import ThreadPoolExecutor

import grpc
from dotenv import load_dotenv

import similarity_pb2
import similarity_pb2_grpc


class SimilarityService(similarity_pb2_grpc.SimilarityServiceServicer):
    def FindSimilarPosts(self, request, context):
        print(f"[gRPC] Получен запрос для поста {request.post.id}", flush=True)
        words = set(re.findall(r"\w+", (request.post.title + " " + request.post.body).casefold()))
        matches = []
        for post in request.candidates:
            if post.id == request.post.id:
                continue
            other_words = set(re.findall(r"\w+", (post.title + " " + post.body).casefold()))
            score = len(words & other_words)
            if score > 0:
                matches.append((score, post.id))
        matches.sort(reverse=True)
        post_ids = [post_id for score, post_id in matches[:5]]
        print(f"[gRPC] Найдены похожие посты {post_ids}", flush=True)
        return similarity_pb2.SimilarPostsResponse(post_ids=post_ids)


if __name__ == "__main__":
    load_dotenv()
    server = grpc.server(ThreadPoolExecutor(max_workers=4))
    similarity_pb2_grpc.add_SimilarityServiceServicer_to_server(SimilarityService(), server)
    address = os.getenv("GRPC_BIND_ADDRESS", "127.0.0.1:50051")
    if server.add_insecure_port(address) == 0:
        raise RuntimeError(f"Не удалось открыть адрес {address}")
    server.start()
    print(f"[gRPC] Сервер запущен на {address}", flush=True)
    try:
        server.wait_for_termination()
    except KeyboardInterrupt:
        server.stop(0).wait()
