"""Word and sentence features for English radio copy."""
from collections import Counter
from pathlib import Path
from statistics import fmean, median, pstdev
from unicodedata import normalize
import re

STOP = set(Path(__file__).with_name("stop.txt").read_text().split())
TOKEN = re.compile(r"\d+(?:\.\d+)+|[^\W_]+(?:['-][^\W_]+)*|[.!?…]+")
TITLES = {"dr", "prof", "ms", "mr", "mrs"}


def sentences(text):
    line = []
    text = normalize("NFKC", text).replace("’", "'").casefold()
    for match in TOKEN.finditer(text):
        token = match.group()
        if token[0] not in ".!?…":
            line.append(token)
        elif line and not (token == "." and line[-1] in TITLES):
            yield line
            line = []
    if line:
        yield line


def ranking(values, size):
    # Counter keeps the first occurrence when frequencies tie.
    return [list(pair) for pair in values.most_common(size)]


def analyse(raw):
    words, starts, lengths = Counter(), Counter(), []
    text = raw.decode("utf-8-sig")
    if "\x00" in text:
        raise ValueError("Binary data in a script.")
    for line in sentences(text):
        lengths.append(len(line))
        starts[line[0]] += 1
        words.update(term for term in line if term not in STOP)
    if not lengths:
        raise ValueError("A script needs at least one word.")
    if max(map(len, words), default=0) > 128 or max(map(len, starts)) > 128:
        raise ValueError("Use words of at most 128 characters.")
    peak = max(lengths)
    stats = dict(mean=fmean(lengths), median=median(lengths),
                 sd=pstdev(lengths), peak=peak, at=lengths.index(peak)+1,
                 distribution=sorted([n, c] for n, c in Counter(lengths).items()))
    return dict(tokens=sum(lengths), lines=len(lengths), lengths=stats,
                words=ranking(words, 50), starts=ranking(starts, 30))


def word_frequency(filename):
    return analyse(Path(filename).read_bytes())["words"]


def sentence_starts(filename):
    return analyse(Path(filename).read_bytes())["starts"]


def sentence_lengths(filename):
    return analyse(Path(filename).read_bytes())["lengths"]
