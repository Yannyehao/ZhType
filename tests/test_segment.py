from zhtype.main import _split_last_chinese_run as split


def test_pure_chinese_single_sentence():
    text = "中介这个工作真的很累。"
    prefix, seg, suffix = split(text)
    assert prefix == ""
    assert seg == text  # trailing 。 stays in segment so LLM can convert it
    assert suffix == ""


def test_blank_line_separates_prior_english_paragraph():
    text = "上一段已经写完了 already done.\n\n这段中文有 habit tracker 在里面。"
    prefix, seg, suffix = split(text)
    assert prefix == "上一段已经写完了 already done.\n\n"
    assert seg == "这段中文有 habit tracker 在里面。"
    assert suffix == ""


def test_leading_english_word_stays_with_chinese_when_no_paragraph_break():
    """BBBoy's habit-tracker case: 'habit tracker也纳入...'
    Without this behavior, the split orphans 'habit tracker' as prefix and
    rejoining yields 'habit trackerAlso include...' with no space.
    """
    text = (
        "habit tracker也纳入，比如说我有什么一直没做，得提醒，"
        "Finanace 没有月度预算目标金额，然后还有bellcenter 得问题，"
        "bell cneter 老有活动得话会影响我出行，"
        "我需要你在google calendar里面提醒我."
    )
    prefix, seg, suffix = split(text)
    assert prefix == ""
    assert seg == text  # trailing . is included in segment for LLM conversion
    assert suffix == ""


def test_no_chinese_returns_whole_as_prefix():
    text = "Plain English with no chinese."
    prefix, seg, suffix = split(text)
    assert prefix == text
    assert seg == ""
    assert suffix == ""


def test_short_embedded_english_kept_inside_segment():
    """Embedded short English run (<20 chars) shouldn't split the paragraph."""
    text = "中文段一。中间一句英文 like this. 再来中文段。"
    prefix, seg, suffix = split(text)
    assert prefix == ""
    assert seg == text
    assert suffix == ""


def test_long_embedded_english_does_split():
    """≥20 consecutive non-CN chars triggers a paragraph boundary."""
    long_english = "this is a much longer english passage with no chinese chars"
    text = f"前面中文。{long_english}后面中文。"
    prefix, seg, suffix = split(text)
    assert prefix.endswith(long_english)
    assert seg == "后面中文。"
    assert suffix == ""


def test_empty_string():
    assert split("") == ("", "", "")


def test_blank_line_with_no_following_chinese_is_not_segment_boundary():
    """If there's no Chinese after the blank line, fall back to whole text."""
    text = "前面中文。\n\nonly english after blank line."
    prefix, seg, suffix = split(text)
    # last_cn anchors at 文; segment includes trailing 。; the blank line
    # plus following English go to suffix (preserved verbatim on paste).
    assert prefix == ""
    assert seg == "前面中文。"
    assert suffix == "\n\nonly english after blank line."


def test_trailing_chinese_period_kept_in_segment_for_conversion():
    """User triggers with 。 — keep it in segment so LLM converts to '.'."""
    prefix, seg, suffix = split("我今天很开心。")
    assert prefix == ""
    assert seg == "我今天很开心。"
    assert suffix == ""


def test_ascii_period_trigger_kept_in_segment():
    prefix, seg, suffix = split("我今天很开心.")
    assert prefix == ""
    assert seg == "我今天很开心."
    assert suffix == ""


def test_post_cursor_text_preserved_as_suffix():
    """User editing mid-block: 'I really enjoy这个工作 this'
    Trailing ' this' (whitespace then alpha) stays in suffix; punctuation
    immediately after a CN char would have been pulled into segment instead."""
    prefix, seg, suffix = split("I really enjoy这个工作 this")
    assert seg.endswith("作")
    assert suffix == " this"
    assert prefix + seg + suffix == "I really enjoy这个工作 this"
