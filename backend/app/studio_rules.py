"""Check generated prose against the same literal cases learners are graded on."""

import ast
import re

from . import studio_python
from .integrations import coursework_runner as runner
from .integrations.coursework_ai import RejectedExercise


NUMBER = r"(?<![\d.])-?\d+(?:\.\d+)?"
INTERVAL = re.compile(
    rf"(?P<lo>{NUMBER})\s*(?:개\s*)?(?P<lower>이상|초과|~|～|∼|–|—|부터|에서)\s*[,~]?\s*"
    rf"(?P<hi>{NUMBER})(?:\s*(?:개\s*)?(?P<upper>이하|미만|까지))?"
)
BOUND = re.compile(rf"(?P<value>{NUMBER})\s*(?P<kind>이상|이하|초과|미만)")
EMPTY = r"(?:빈\s*(?:입력\s*)?(?:목록|리스트|배열)|비어\s*있|\[\])"
EMPTY_RETURN = re.compile(
    EMPTY + r".{0,20}?(?P<value>빈\s*(?:목록|리스트|배열)|\[\]|-?\d+(?:\.\d+)?|True|False|None|'[^']*'|\"[^\"]*\")"
    r"\s*(?:을|를|이|가)?\s*(?:반환|돌려|리턴|출력|입니다|이다|이어야)")
DUPLICATES = r"중복(?:된?\s*(?:값|요소|항목|이름|원소))?(?:을|를|은|는)?\s*"
UNIQUE = re.compile(DUPLICATES + r"(?:제거|제외|없이)|한\s*번씩만")
DEDUP_ACTION = re.compile(r"에서(?:는|도)?\s*(?=" + DUPLICATES + r"(?:제거|제외))")
INPUT_LIST = re.compile(r"주어|입력받|입력(?:됩|된)")
KEEP_DUPLICATES = re.compile(r"중복(?:된?\s*(?:값|요소|항목|이름))?(?:을|를|도)?\s*(?:그대로|유지|포함)")
FIXED_LENGTH = re.compile(r"(?:목록|리스트|배열)\s*(?:의\s*)?길이(?:는|가)?\s*(?:정확히\s*)?"
                          r"(?P<count>\d+)\s*(?:개)?\s*(?=입니다|이다|인\s|이며|(?:으)?로\s*고정|$)")
COUNTED_INPUT = re.compile(r"(?<![\d.])(?P<count>\d+)\s*개(?:의)?\s*(?:점수|정수|숫자|값|항목|원소|요소)"
                           r"(?:를|을|가|이)?\s*(?:입력받|입력(?:으로|합|한|하|된)|주어)")
EVALUATIONS = re.compile(r"(?P<person>참가자|지원자|선수|학생|연주자)(?:들)?(?:은|는|이|가|마다)\s*"
                         r"(?:각각\s*|총\s*|정확히\s*)*(?P<count>\d+)\s*(?:번|회)(?:의)?\s*"
                         r"(?:(?:실력|기량|수행|연주)(?:을|를)?\s*)?(?:평가|채점)(?:를|을)?\s*받")
SERIES = re.compile(r"(?P<first>\d+)\s*(?P<unit>이닝|회|마디|라운드|일차)\s*(?:부터|에서)\s*"
                    r"(?P<last>\d+)\s*(?P=unit)\s*까지")


def _fail(code, message):
    raise RejectedExercise(message, code)


def _named_parameters(text, names):
    return [i for i, name in enumerate(names) if re.search(r"(?<![A-Za-z0-9_])" + re.escape(name) +
                                                            r"(?![A-Za-z0-9_])", text)]


def _check_fixed_counts(sentences, names, cases):
    list_indices = [i for i in range(len(names)) if all(isinstance(c["args"][i], list) for c in cases)]
    for i, sentence in enumerate(sentences):
        if re.search(r"예를\s*들|예시|가령", sentence):
            continue
        span = SERIES.search(sentence)
        if (span and re.search(r"기록|점수|데이터", sentence[span.end():]) and re.search(r"목록|리스트|배열", sentence)
                and not re.search(r"일부|최대|현재까지|중에서|선택|누락|생략|진행된", sentence)):
            count = int(span["last"]) - int(span["first"]) + 1
            named = [j for j in _named_parameters(sentence, names) if j in list_indices]
            targets = named or list_indices
            if any(len(c["args"][j]) != count for c in cases for j in targets):
                _fail("input_length", "지문은 시작부터 끝까지 모든 회차의 기록을 요구하지만 채점 목록의 길이가 다릅니다. "
                      "전체 회차를 제공하거나 실제로 기록된 회차만 받는다고 명시하세요.")
        claims = list(COUNTED_INPUT.finditer(sentence))
        # An output length or an input range is not an exact input length.
        claims.extend(m for m in FIXED_LENGTH.finditer(sentence)
                      if not re.search(r"(?:출력|결과|반환)(?:할|하는|되는)?\s*$", sentence[:m.start()]))
        for evaluation in EVALUATIONS.finditer(sentence):
            following = sentence[evaluation.end():] + " " + " ".join(sentences[i+1:i+2])
            if re.search(evaluation["person"] + r"(?:의|별)\s*(?:평가\s*)?점수\s*(?:목록|리스트|배열)", following):
                claims.append(evaluation)
        for claim in claims:
            before = sentence[:claim.start("count")]
            if re.search(r"(?:최대|최소|최다|많아야|적어도|최대치|[~～∼–—]|부터|에서)\s*$", before):
                continue
            if re.match(r"\s*(?:개)?\s*인\s*(?:경우|때)", sentence[claim.end("count"):]):
                continue
            named = [j for j in _named_parameters(sentence, names) if j in list_indices]
            targets = named or list_indices
            if len(targets) == 1 and any(len(c["args"][targets[0]]) != int(claim["count"]) for c in cases):
                _fail("input_length", "설명에서 정한 목록의 길이·평가 횟수와 채점 입력의 항목 수가 다릅니다. "
                      "모든 테스트가 같은 개수를 쓰게 하거나, 가변 길이라면 설명의 고정 개수를 삭제하세요.")


def _check_run_counts(text, names, cases):
    # A raw run count is nonnegative. Signed scores, corrections and differentials are separate inputs.
    if re.search(r"감점|조정|득실|(?:점수|득점)(?:의)?\s*(?:차|변화|증감)", text):
        return
    for sentence in re.split(r"[.?!\n]", text):
        count = re.search(r"이닝(?:별|마다)\s*(?:의\s*)?득점(?:\s*수)?(?:의)?\s*(?:목록|리스트|배열)", sentence)
        if not count or re.match(r"\s*(?:을|를)?\s*(?:반환|출력|돌려)", sentence[count.end():]):
            continue
        indices = [i for i in range(len(names)) if all(isinstance(c["args"][i], list) for c in cases)]
        named = [i for i in _named_parameters(sentence, names) if i in indices]
        targets = named or indices
        if len(targets) == 1 and any(type(v) in (int, float) and v < 0 for c in cases for v in c["args"][targets[0]]):
            _fail("input_range", "이닝별 실제 득점 수는 음수가 될 수 없습니다. 채점 예시를 0 이상의 득점 수로 작성하세요.")


def _bounds(sentence):
    spans = []
    for m in INTERVAL.finditer(sentence):
        if m["lower"] not in ("이상", "초과") or m["upper"]:
            yield m, m["lo"], m["hi"], m["lower"] == "초과", m["upper"] == "미만"
            spans.append(m.span())
    for m in BOUND.finditer(sentence):
        if not any(start <= m.start() < end for start, end in spans):
            lower = m["kind"] in ("이상", "초과")
            yield m, m["value"] if lower else None, None if lower else m["value"], m["kind"] == "초과", m["kind"] == "미만"


def _check_ranges(sentence, names, cases, measurement_lengths=False):
    for match, lo, hi, strict_lo, strict_hi in _bounds(sentence):
        before = sentence[:match.start()]
        after = sentence[match.end():]
        # A filter's selection interval is a property of its results, not a restriction on inputs.
        if (re.match(r"\s*(?:이면|일\s*(?:때|경우)|인\s*[^.,]{0,40}(?:만\s|개수|의\s*수|합계))", after)
                or re.search(r"(?:만\s*(?:선택|골라|반환|포함|추출|합산)|(?:골라|걸러|필터링))", after)):
            continue
        lengths = bool(re.search(r"(?:길이|원소\s*수|항목\s*수)(?:는|가|가\s*각각)?\s*[:(]?\s*$", before))
        if measurement_lengths and re.search(r"(?:각|음표의?|곡의?|트랙의?)\s*길이(?:는|가)?\s*$", before):
            lengths = False
        clause = before.rsplit(",", 1)[-1]
        indices = _named_parameters(clause, names)
        output_range = re.search(r"(?:출력|결과|반환)(?:값|물)?(?:의\s*길이|의\s*범위)?(?:은|는|가)?\s*[:(]?\s*$", clause)
        if not indices and re.search(r"최종\s*[가-힣]{1,8}(?:은|는|가)\s*$", clause):
            output_range = True
        if not indices and lengths and re.search(r"목록|리스트|배열", clause):
            lists = [i for i in range(len(names)) if all(isinstance(c["args"][i], list) for c in cases)]
            if len(lists) == 1:
                indices = lists
        if not indices and "초기" in clause:
            initial = [i for i, n in enumerate(names) if n.startswith(("initial", "start_"))]
            if len(initial) == 1:
                indices = initial
        if not indices and not output_range:
            both = len(names) == 2 and re.search(r"두\s*\w+(?:\s*(?:모두|각각|전부))\s*$", clause)
            if len(names) > 1 and not both and not re.search(r"(?:모든|각각의|두\s*(?:입력|목록|리스트))", clause):
                _fail("input_range", "수치 범위가 어느 매개변수나 반환값에 해당하는지 명시하세요.")
            indices = range(len(names))
        lower = (float(lo) if "." in lo else int(lo)) if lo else None
        upper = (float(hi) if "." in hi else int(hi)) if hi else None
        for case in cases:
            inputs = case["args"]
            subjects = [case["output"]] if output_range else [inputs[i] for i in indices]
            for subject in subjects:
                values = [len(subject)] if lengths and isinstance(subject, list) else (
                    subject if isinstance(subject, list) else [subject])
                for value in values:
                    if type(value) not in (int, float):
                        continue
                    if ((lower is not None and (value < lower or (strict_lo and value == lower)))
                            or (upper is not None and (value > upper or (strict_hi and value == upper)))):
                        _fail("input_range", "설명에서 정한 수치 범위와 채점 입력·출력의 값 또는 길이가 다릅니다. "
                              "어느 매개변수의 범위인지 밝히고 모든 예시를 그 범위에 맞추세요.")


def _probe(fn, args, cases, evaluate, reason):
    for case in cases:
        if studio_python.matches(case["args"], args):
            return case["output"]
    if len(cases) >= runner.MAX_TESTS:
        _fail(reason, "채점 테스트 수 제한 안에서 문제 설명의 경계 조건을 구분하는 입력을 포함하세요.")
    try:
        output = evaluate(args)
        runner.require(studio_python.json_safe(output))
        studio_python.test_case(f"assert {fn.name}({', '.join(map(repr, args))}) == {output!r}")
    except (ValueError, ArithmeticError, IndexError, TypeError, NameError, SyntaxError):
        _fail(reason, "설명에 나온 경계 입력에서 참조 함수를 실행할 수 없습니다. 입력 조건과 반환값을 확인하세요.")
    cases.append({"args": args, "output": output})
    return output


def _empty_rule(sentences, names, fn, cases, evaluate):
    list_indices = [i for i in range(len(names)) if all(type(c["args"][i]) is list for c in cases)]
    for sentence in sentences:
        match = EMPTY_RETURN.search(sentence)
        if not match:
            continue
        raw = match["value"]
        try:
            value = [] if raw.startswith("빈") else ast.literal_eval(raw)
        except (ValueError, SyntaxError):
            _fail("empty_list", "빈 입력의 반환값을 하나의 명확한 리터럴로 작성하세요.")
        clause = sentence[:match.start("value")]
        indices = _named_parameters(clause, names) or list_indices
        if not indices or not set(indices).issubset(list_indices):
            _fail("empty_list", "빈 목록을 받는 매개변수와 기대 반환값을 명시하세요.")
        if len(indices) > 1 and not re.search(r"모두|전부|둘\s*다|하나라도|어느|하나가", clause):
            _fail("empty_list", "여러 목록 중 어느 입력이 비었을 때의 반환값인지 명시하세요.")
        groups = [[i] for i in indices] if re.search(r"하나라도|어느|하나가", clause) else [indices]
        for group in groups:
            for c in list(cases):
                args = [[] if i in group else arg for i, arg in enumerate(c["args"])]
                actual = _probe(fn, args, cases, evaluate, "empty_list")
                if actual != value or type(actual) is not type(value):
                    _fail("empty_list", "설명의 빈 목록 반환값이 채점 결과와 다릅니다. 빈 입력을 실제로 계산해 설명과 예시를 통일하세요.")
    empty = [c for c in cases if any(arg == [] for arg in c["args"])]
    if not empty:
        return []
    if len(names) == 1:
        return [f"빈 목록을 입력하면 {empty[0]['output']!r}을 반환합니다."]
    # Other arguments may affect the result. Document exact calls rather than promising a universal value.
    shortest = min(empty, key=lambda c: len(repr(c["args"])))
    return ["빈 목록 입력 예시: " + ", ".join(f"{n}={arg!r}" for n, arg in zip(names, shortest["args"])) +
            f" → {shortest['output']!r}."]


def _intersection_rules(text, fn, names, cases, evaluate):
    """Use distinguishing inputs to verify the order and repetition policy of a stated intersection."""
    values = [v for case in cases for arg in case["args"] for v in arg]
    if not all(type(v) in (str, int) and type(v) is type(values[0]) for v in values) or len(set(values)) < 2:
        _fail("list_policy", "교집합에 서로 다른 같은 자료형의 값을 넣어 중복·순서 규칙을 구분하는 예시를 작성하세요.")
    labels = list(dict.fromkeys(values))
    a, b = sorted(labels[:2])
    # Distinguish left/right order from either sort direction and from duplicate preservation.
    for args in [([b, a, b], [a, b, a]), ([a, b, a], [b, a, b])]:
        _probe(fn, list(args), cases, evaluate, "list_policy")

    def result_for(case, order, unique):
        left, right = case["args"]
        source, other = (right, left) if order == names[1] else (left, right)
        result = [v for v in source if v in other]
        if unique:
            result = list(dict.fromkeys(result))
        return sorted(result, reverse=order == "내림차순") if order in ("오름차순", "내림차순") else result

    for order in (*names, "오름차순", "내림차순"):
        for unique in (True, False):
            if all(result_for(c, order, unique) == c["output"] for c in cases):
                if (unique and KEEP_DUPLICATES.search(text)) or (not unique and UNIQUE.search(text)):
                    break
                order_claims = [n for n in names if re.search(re.escape(n) + r"[\x60]?(?:의|에\s*나온)?\s*순서", text)]
                for n, ordinal in zip(names, (r"(?:첫\s*번째|첫째|첫)", r"(?:두\s*번째|둘째)")):
                    if re.search(ordinal + r"\s*(?:목록|리스트|배열|명단)(?:의|에\s*나온)?\s*순서", text):
                        order_claims.append(n)
                if any(claim != order for claim in order_claims):
                    break
                ordering = f"{order}의 입력 순서" if order in names else order
                duplicates = "같은 항목은 처음 한 번만 담습니다." if unique else "중복된 항목도 담습니다."
                return [f"공통 항목을 {ordering}대로 반환합니다. {duplicates}"]
    _fail("list_policy", "교집합을 어느 목록의 순서로 반환하며 중복을 몇 번 담는지 명시하고 테스트와 일치시키세요.")


def _check_list_claims(sentence, names, cases):
    # In "오름차순으로 주어진 목록에서 중복을 제거", only the sort order describes the input.
    indices = _named_parameters(sentence, names) or range(len(names))
    action = DEDUP_ACTION.search(sentence)
    if action and INPUT_LIST.search(sentence, 0, action.start()):
        _check_list_policy(sentence[:action.start()], indices, cases, input_claim=True)
        _check_list_policy(sentence[action.end():], indices, cases, input_claim=False)
        return
    input_claim = bool(INPUT_LIST.search(sentence) and not re.search(r"반환|출력|돌려", sentence))
    _check_list_policy(sentence, indices, cases, input_claim)


def _check_list_policy(sentence, indices, cases, input_claim):
    ascending = "오름차순" in sentence
    descending = "내림차순" in sentence
    unique = UNIQUE.search(sentence)
    preserve = re.search(r"순서(?:를|는)?\s*(?:그대로|유지)", sentence)
    if not (ascending or descending or unique or preserve):
        return
    for case in cases:
        inputs = [case["args"][i] for i in indices if isinstance(case["args"][i], list)]
        output = case["output"]
        if preserve and not input_claim and len(inputs) == 1 and isinstance(output, list):
            source = inputs[0]
            # Selection/deduplication keeps a subsequence. Transformed values have a different domain.
            if all(v in source for v in output):
                remaining = iter(source)
                if any(v not in remaining for v in output):
                    _fail("list_policy", "원래 순서를 유지한다는 설명과 채점 예시의 반환 순서가 다릅니다.")
        for values in inputs if input_claim else [output]:
            if not isinstance(values, list):
                continue
            if unique and any(v in values[:index] for index, v in enumerate(values)):
                _fail("list_policy", "설명에서 중복 제거를 요구한 목록에 같은 값이 여러 번 있습니다.")
            if ascending or descending:
                try:
                    ordered = sorted(values, reverse=descending)
                except TypeError:
                    _fail("list_policy", "정렬하려는 목록의 값은 서로 비교 가능한 자료형이어야 합니다.")
                if ordered != values:
                    _fail("list_policy", "설명에 명시한 정렬 방향과 채점 예시의 순서가 다릅니다.")


def grading_rules(text, fn, cases, evaluate):
    names = [arg.arg for arg in fn.args.args]
    sentences = re.split(r"\.(?!\d)|[!?\n]|。", text)
    rules = _empty_rule(sentences, names, fn, cases, evaluate)
    list_results = all(isinstance(c["output"], list) for c in cases)
    if (list_results and len(names) == 2 and all(isinstance(a, list) for c in cases for a in c["args"])
            and re.search(r"교집합|공통|모두\s*포함", text)):
        rules.extend(_intersection_rules(text, fn, names, cases, evaluate))
    body = fn.body[1:] if ast.get_docstring(fn) is not None else fn.body
    match body:
        case [ast.Return(value=ast.Call(func=ast.Name(id="sorted"), args=[ast.Name(id=arg)], keywords=[]))] if arg in names:
            i = names.index(arg)
            sample = next((c["args"] for c in cases if isinstance(c["args"][i], list) and len(c["args"][i]) >= 2), None)
            if sample and not re.search(r"중복\s*(?:없는|없이\s*주어|되지\s*않)", text):
                args = sample.copy()
                args[i] = [*sample[i][:-1], sample[i][0]]
                _probe(fn, args, cases, evaluate, "list_policy")
                rules.append("오름차순으로 정렬하고, 중복된 값은 입력에 등장한 횟수만큼 담습니다.")
    _check_fixed_counts(sentences, names, cases)
    _check_run_counts(text, names, cases)
    measurement_lengths = bool(re.search(r"(?:음표|곡|트랙)(?:의|별)?\s*길이", text))
    for sentence in sentences:
        _check_ranges(sentence, names, cases, measurement_lengths)
        _check_list_claims(sentence, names, cases)
    if list_results and not any("순서" in line or "차순" in line for line in rules):
        rules.append("반환 목록은 예시의 항목 순서와 같은 값의 등장 횟수까지 일치해야 합니다.")
    return rules
