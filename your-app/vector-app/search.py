"""ベクトルどうしの近さ（コサイン類似度）を計算し、質問に意味が近い資料を探す。

さらに、ベクトル検索とキーワード検索の結果を、順位を使って1つに合わせる。
"""
import math

from keyword_search import add_words, expand_keywords, extract_words, search_by_keyword


def cosine_similarity(a, b):
    """2つのベクトルの向きがどれだけ近いかを、-1〜1の数で返す。

    1に近いほど意味が近い。同じ向きなら1、関係がなければ0に近くなる。
    計算式: (a と b の内積) ÷ (a の長さ × b の長さ)
    """
    dot = 0.0       # 内積: 同じ位置の数どうしを掛けて、全部足したもの
    a_length = 0.0  # a の長さの2乗
    b_length = 0.0  # b の長さの2乗
    for i in range(len(a)):
        dot += a[i] * b[i]
        a_length += a[i] * a[i]
        b_length += b[i] * b[i]
    if a_length == 0 or b_length == 0:
        return 0.0  # 長さ0のベクトルは向きが無いので、0とする
    return dot / (math.sqrt(a_length) * math.sqrt(b_length))


def search_documents(question_vector, documents, top_k, min_similarity):
    """質問のベクトルに近い資料を、近い順に top_k 件まで返す。

    類似度が min_similarity より小さい資料は、関係が薄いとみなして返さない。
    返す資料には、類似度を 'score' として追加する（ベクトルそのものは返さない）。
    """
    results = []
    for document in documents:
        score = cosine_similarity(question_vector, document['vector'])
        if score >= min_similarity:
            results.append({
                'id': document['id'],
                'source': document['source'],
                'slide': document['slide'],
                'title': document['title'],
                'heading': document['heading'],
                'body': document['body'],
                'score': score,
            })

    # 類似度の大きい順に並べる。
    results.sort(key=get_score, reverse=True)
    return results[:top_k]


def get_score(result):
    """並べ替えで使う。資料の類似度を返す。"""
    return result['score']


def reciprocal_rank_fusion(rank_lists, weights, k=60):
    """複数の検索結果を、順位だけを使って1つにまとめ、資料IDごとの点数を返す。

    weights は、検索結果ごとの重み。大きいほど、その検索の順位が強く効く。
    各検索での順位から 重み / (k + 順位) を求めて足す。
    """
    scores = {}
    for i in range(len(rank_lists)):
        rank = 0
        for doc_id in rank_lists[i]:
            rank += 1
            scores[doc_id] = scores.get(doc_id, 0) + weights[i] / (k + rank)
    return scores


def hybrid_search(question, question_vector, documents, top_k, min_similarity, candidate_k=10):
    """ベクトル検索とキーワード検索を合わせて、上位 top_k 件を返す。

    返す資料の 'score' は、順位を合わせた点数（大きいほど上位）。
    'vector_rank' と 'keyword_rank' は、それぞれの検索での順位。その検索に出なければ None。
    """
    # 1. ベクトル検索。合わせる前に候補が落ちないよう、多めに取る。
    vector_results = search_documents(question_vector, documents, candidate_k, min_similarity)
    vector_ids = []
    for result in vector_results:
        vector_ids.append(result['id'])

    # 2. キーワード検索。
    add_words(documents)
    keywords = expand_keywords(extract_words(question), question)
    keyword_results = search_by_keyword(keywords, documents, candidate_k)
    keyword_ids = []
    for result in keyword_results:
        keyword_ids.append(result['id'])

    
    scores = reciprocal_rank_fusion([vector_ids, keyword_ids], [1, 2])
    merged_ids = sorted(scores, key=scores.get, reverse=True)

    # 4. IDから資料を引いて、結果の形にする。
    documents_by_id = {}
    for document in documents:
        documents_by_id[document['id']] = document

    results = []
    for doc_id in merged_ids[:top_k]:
        document = documents_by_id[doc_id]
        vector_rank = None
        if doc_id in vector_ids:
            vector_rank = vector_ids.index(doc_id) + 1
        keyword_rank = None
        if doc_id in keyword_ids:
            keyword_rank = keyword_ids.index(doc_id) + 1
        results.append({
            'id': document['id'],
            'source': document['source'],
            'slide': document['slide'],
            'title': document['title'],
            'heading': document['heading'],
            'body': document['body'],
            'score': scores[doc_id],
            'vector_rank': vector_rank,
            'keyword_rank': keyword_rank,
        })
    return results