"""Разбор свободного поискового запроса к технологическим картам.

Здесь мы только распознаём параметры. Применение фильтров к картам
находится в apps.weldingcards.views, потому что поиск не должен напрямую
зависеть от представления API.

ВАЖНО: цифры внутри марки стали (например, 12Х18Н10Т) не являются
толщинами. Поэтому сначала распознаём марку из справочника (включая
сокращённые формы и обозначения в скобках), удаляем совпавший участок
и только затем ищем размеры.
"""

import re
from difflib import SequenceMatcher
from decimal import Decimal

from apps.materials.models import Material


# Принимаем русскую и английскую запись единиц и десятичную запятую.
# (?<!\w) не позволяет начать число посреди названия детали/марки.
_NUMBER = r"\d+(?:[.,]\d+)?"
_THICKNESS_RANGE = re.compile(
    rf"(?<!\w)(?:от\s+)?(?P<first>{_NUMBER})\s*(?:-|–|—|\.\.|до)\s*"
    rf"(?P<second>{_NUMBER})\s*(?:мм|mm)(?!\w)",
    re.IGNORECASE,
)
_THICKNESS_WITH_UNIT = re.compile(
    rf"(?<!\w)(?P<value>{_NUMBER})\s*(?:мм|mm)(?!\w)",
    re.IGNORECASE,
)
_THICKNESS_LABEL = re.compile(
    rf"(?<!\w)толщин(?:а|ы|е|у|ой)?\s*[:=]?\s*(?P<value>{_NUMBER})(?!\w)",
    re.IGNORECASE,
)
# Диапазон без «мм» распознаём только если это ОТДЕЛЬНЫЙ фрагмент.
# Поэтому «2-10» — диапазон, а «ВТ1-0» и «АБВ-123» — нет.
_THICKNESS_RANGE_NO_UNIT = re.compile(
    rf"(?<!\S)(?:от\s+)?(?P<first>{_NUMBER})\s*(?:-|–|—|\.\.|до)\s*"
    rf"(?P<second>{_NUMBER})(?!\S)",
    re.IGNORECASE,
)
_SINGLE_NUMBER = re.compile(rf"{_NUMBER}\Z")


def _decimal(value: str) -> Decimal:
    """Возвращаем Decimal: толщина в БД тоже DecimalField, не float."""
    return Decimal(value.replace(",", "."))


# На схемах и в обозначениях часто смешиваются русские и латинские буквы:
# русская Х и английская X внешне одинаковы, как и Н/H, Т/T и др.
# Нормализуем ТОЛЬКО при поиске марки, не меняя исходные значения БД.
# Это не транслитерация и не попытка считать разные марки аналогами.
# Таблица намеренно ограничена внешне совпадающими символами.
_LATIN_LOOKALIKES = str.maketrans({
    "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H",
    "О": "O", "Р": "P", "С": "C", "Т": "T", "У": "Y", "Х": "X",
})


def _mark_key(text: str) -> str:
    """Техническое обозначение для поиска; число символов не меняется.

    Сохраняем позиции символов, чтобы найденную марку можно было удалить
    из ИСХОДНОЙ строки и правильно распознать записанную после неё толщину.
    """
    return "".join(
        ch.upper().translate(_LATIN_LOOKALIKES) if len(ch.upper()) == 1 else ch
        for ch in text
    )


def _mark_names(mark: str) -> tuple[str, ...]:
    """Возвращаем допустимые обозначения ОДНОГО материала из справочника.

    Пример: '03Х12Н10МТР (ВНС-25)' можно найти по полному имени,
    по '03Х12Н10МТР' или по 'ВНС-25'. Это разные названия одной записи,
    а не автоматическое объявление похожих материалов взаимозаменяемыми.
    """
    names = [mark]
    match = re.fullmatch(r"(.*?)\s*\(([^()]+)\)\s*", mark)
    if match:
        names.extend([match.group(1).strip(), match.group(2).strip()])
    # Убираем повторения и пустые наименования.
    return tuple(dict.fromkeys(name for name in names if name))


def _find_material(query: str) -> tuple[str, int, int] | None:
    """Ищет реальную запись справочника, возвращает её марку и границы.

    Выбираем самое длинное совпадение: полная марка важнее короткого
    обозначения в скобках, если в запросе присутствуют оба варианта.
    Позиции нужны для удаления только распознанной марки, не всей строки.
    """
    normalized = _mark_key(query)
    found = None
    for mark in Material.objects.values_list("marka", flat=True):
        if not mark:
            continue
        for name in _mark_names(mark):
            value = _mark_key(name)
            if len(value) < 3:
                continue
            match = re.search(rf"(?<!\w){re.escape(value)}(?!\w)", normalized)
            if match:
                candidate = (len(value), mark == name, mark, match.start(), match.end())
                if found is None or candidate[:2] > found[:2]:
                    found = candidate
    if found is None:
        return None
    return found[2], found[3], found[4]



def _material_lookup_key(text: str) -> str:
    """Нормализация для СОПОСТАВЛЕНИЯ целого обозначения, не поиска позиции.

    Знак дефиса и латинские двойники нормализуются, но дефис не удаляем:
    ВНС-16 и ВНС16 не объявляем одинаковыми марками автоматически.
    """
    return _mark_key(re.sub(r"[‐‑‒–—−]", "-", text.strip()))


def resolve_material_mark(value: str) -> tuple[int, str] | None:
    """Найти единственный материал по точной марке или её обозначению в скобках.

    Совпадение проверяем по *целому* обозначению, а не по его фрагменту.
    Если одинаковый псевдоним встретился у двух разных материалов,
    ничего не выбираем без подтверждения технолога.
    """
    needle = _material_lookup_key(value)
    if len(needle) < 3:
        return None
    matches = {
        material_id: marka
        for material_id, marka in Material.objects.values_list("id", "marka")
        if any(_material_lookup_key(alias) == needle for alias in _mark_names(marka))
    }
    if len(matches) != 1:
        return None
    return next(iter(matches.items()))


def suggest_material_marks(value: str, *, limit: int = 3) -> list[str]:
    """Предлагает возможные исправления опечаток, НИКОГДА не подменяет марку.

    Сравниваем только с реальными обозначениями из справочника (включая
    официальное сокращение в скобках). Возвращаем близкое к введённому
    имя, чтобы пользователь сам решил, подходит ли предложенное исправление.
    """
    needle = _material_lookup_key(value)
    if len(needle) < 4 or len(needle) > 100 or any(char.isspace() for char in needle):
        return []
    if resolve_material_mark(value) is not None:
        return []

    results: list[tuple[float, str]] = []
    for marka in Material.objects.values_list("marka", flat=True):
        best = max(
            ((SequenceMatcher(None, needle, _material_lookup_key(alias)).ratio(), alias)
             for alias in _mark_names(marka)),
            default=(0.0, ""),
        )
        if best[0] >= 0.75:
            results.append(best)

    results.sort(key=lambda item: (-item[0], item[1]))
    return list(dict.fromkeys(alias for _, alias in results))[:limit]


def material_ids_containing(fragment: str) -> list[int]:
    """ID материалов, в марке которых встречается введённый фрагмент.

    Применяем одинаковое приведение русских/латинских похожих букв
    к запросу и к справочнику. Не подбираем материалы-аналоги!

    Сейчас справочник небольшой, и поиск выполняется по его записям.
    При большом числе материалов потребуется индекс нормализованных марок.
    """
    needle = _mark_key(fragment.strip())
    if len(needle) < 2:
        return []
    return [
        material_id
        for material_id, marka in Material.objects.values_list("id", "marka")
        if needle in _mark_key(marka)
    ]


def split_query(query: str) -> tuple[dict, list[str]]:
    """Разобрать запрос на точные параметры и оставшиеся текстовые слова.

    Важно НЕ терять незнакомую часть запроса: даже если пользователь ввёл
    неполную марку («12Х») или название способа («ручная»), API обязан
    искать их обычным текстовым поиском.

    Возвращаем:
      (словарь материал/толщина, список текстовых фрагментов).
    """
    result: dict = {}
    if not query or not query.strip():
        return result, []

    remainder = query.strip()
    found = _find_material(remainder)
    if found is not None:
        mark, start, end = found
        result["material"] = mark
        remainder = remainder[:start] + " " + remainder[end:]

    values: list[Decimal] = []

    def extract_range(match: re.Match[str]) -> str:
        values.extend((_decimal(match.group("first")), _decimal(match.group("second"))))
        return " "

    def extract_value(match: re.Match[str]) -> str:
        values.append(_decimal(match.group("value")))
        return " "

    # Сначала интервалы, после — одиночные значения.
    remainder = _THICKNESS_RANGE.sub(extract_range, remainder)
    remainder = _THICKNESS_RANGE_NO_UNIT.sub(extract_range, remainder)
    remainder = _THICKNESS_WITH_UNIT.sub(extract_value, remainder)
    remainder = _THICKNESS_LABEL.sub(extract_value, remainder)

    # «12Х18Н10Т 8» можно трактовать однозначно: после распознанной
    # марки осталось единственное число. Отдельное «8» оставляем текстом.
    bare = remainder.strip()
    if not values and "material" in result and _SINGLE_NUMBER.fullmatch(bare):
        values.append(_decimal(bare))
        remainder = ""

    if values:
        result["thickness_min"] = min(values)
        result["thickness_max"] = max(values)

    # Служебные слова описывают объект, но не должны мешать поиску
    # номера детали или карты: «деталь АБВ-123» -> «АБВ-123».
    stop_words = {
        "деталь", "карта", "техкарта", "марка",
        "толщина", "толщины", "толщине", "толщину", "толщиной",
    }
    words = [
        word for word in re.split(r"[\s,;]+", remainder.strip())
        if word and word.casefold() not in stop_words
    ]
    return result, words


def parse_query(query: str) -> dict:
    """Старый публичный интерфейс парсера (используется тестами и API).

    Возвращаем только структурированные параметры; свободные слова
    доступны через split_query(), чтобы их отдельно искал ViewSet.
    """
    return split_query(query)[0]
