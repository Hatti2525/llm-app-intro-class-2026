"""Janomeで文章を単語に分け、質問に関係する資料を探す。"""
import math

from janome.tokenizer import Tokenizer

# 辞書の読み込みに時間がかかるので、起動時に1回だけ作って使い回す。
tokenizer = Tokenizer()

# 検索に使う品詞。助詞（は・を・に）や記号（？）は使わない。
USE_PARTS = ['名詞', '動詞', '形容詞']

# 名詞のうち、意味の薄いもの。「の」は非自立、「それ」は代名詞、「提出物」の「物」は接尾。
SKIP_DETAILS = ['非自立', '代名詞', '接尾']

# どの文章にも出てくるため、検索の手がかりにならない語。
STOP_WORDS = ['する', 'ある', 'いる', 'なる', 'できる', 'れる', 'られる',
              '持つ', '挙げる', '教える', '知る']

# 質問の言葉と、資料で使われている言葉の違いを埋める辞書。
# 資料の単語は小文字にそろえるので、右側は小文字で書く。
SYNONYMS = {
    '射程': ['range'],
    'クールダウン': ['cd'],
    'マナ': ['mn'],
}


CHAMPION_NAMES = [
    'アイバーン', 'アカリ', 'アクシャン', 'アジール', 'アッシュ', 'アニビア', 'アニー',
    'アフェリオス', 'アムム', 'アリスター', 'アンベッサ', 'アーゴット', 'アーリ',
]


ALIASES = {
    'アフェ': 'アフェリオス',
}


def extract_words(text):
    """文章から検索に使う単語のリストを返す。

    例: 'SQLiteに保存するには？' → ['sqlite', '保存']
    """
    words = []
    for token in tokenizer.tokenize(text):
        # part_of_speech は '名詞,サ変接続,*,*' のような文字列なので、カンマで分ける。
        parts = token.part_of_speech.split(',')
        if parts[0] not in USE_PARTS:
            continue
        if parts[1] in SKIP_DETAILS:
            continue

        # 基本形にそろえる。「閉じて」の「閉じ」→「閉じる」。
        word = token.base_form
        if word == '*':
            # 辞書に無い語は基本形が '*' になるので、文章に書かれた形を使う。
            word = token.surface
        # 'SQLite' と 'sqlite' を同じ語として扱う。
        word = word.lower()

        if word in STOP_WORDS:
            continue
        if word not in words:  # 同じ語は1回だけ入れる
            words.append(word)
    return words


def expand_keywords(keywords, question):
    """検索語に、別の言い方と、チャンピオンの名前を足して返す。"""
    expanded = list(keywords)

    # 「射程」→「range」のような、別の言い方を足す。
    for keyword in keywords:
        for other in SYNONYMS.get(keyword, []):
            if other not in expanded:
                expanded.append(other)

    # チャンピオンの名前は、質問の文章にそのまま含まれるかで見つける。
    for name in CHAMPION_NAMES:
        if name in question and name not in expanded:
            expanded.append(name)

    # 略称（「アフェ」など）が含まれていたら、正式な名前も足す。
    for alias in ALIASES:
        if alias in question and ALIASES[alias] not in expanded:
            expanded.append(ALIASES[alias])
    return expanded


def add_words(documents):
    """資料に 'words' が無ければ、本文などから単語を作って入れる。

    ベクトルアプリのDBには単語を保存していないので、読み込んだ資料に対して、
    起動後の最初の検索で1回だけ作る。2回目以降は、作り済みなので何もしない。
    """
    for document in documents:
        if 'words' in document:
            continue
        text = document['title'] + '\n' + document['heading'] + '\n' + document['body']
        document['words'] = extract_words(text)
        # チャンピオンの名前も、Janomeの切り方に頼らず、本文に含まれていれば単語に足す。
        for name in CHAMPION_NAMES:
            if name in text and name not in document['words']:
                document['words'].append(name)


def search_by_keyword(keywords, documents, top_k):
    """検索語を含む資料を、点数の高い順に top_k 件まで返す。

    少ない資料にしか出ない言葉ほど、点数を高くする。
    どの資料にも出る言葉（「スキル」など）は、点数が0になり、順位に影響しない。
    資料の単語（document['words']）は、add_words() が extract_words() で作ったもの。
    """
    total = len(documents)

    # 各検索語が、いくつの資料に含まれるかを数える。
    counts = {}
    for keyword in keywords:
        counts[keyword] = 0
        for document in documents:
            if keyword in document['words']:
                counts[keyword] += 1

    results = []
    for document in documents:
        score = 0.0
        for keyword in keywords:
            if keyword in document['words']:
                # 含む資料が少ないほど、大きな点数になる。
                score += math.log(total / counts[keyword])

        if score > 0:
            results.append({
                'id': document['id'],
                'source': document['source'],
                'slide': document['slide'],
                'title': document['title'],
                'heading': document['heading'],
                'body': document['body'],
                'score': score,
            })

    # スコアの大きい順に並べる。同じスコアなら資料IDの小さい順のまま。
    results.sort(key=get_score, reverse=True)
    return results[:top_k]


def get_score(result):
    """並べ替えで使う。資料のスコアを返す。"""
    return result['score']