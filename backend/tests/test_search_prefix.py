from app.search import _prefix_tsquery


def test_document_prefix_query_uses_words_without_tsquery_operators():
    assert _prefix_tsquery("observat") == "observat:*"
    assert _prefix_tsquery("plan & observat | annexe") == "plan:* & observat:* & annexe:*"
    assert _prefix_tsquery("!!!") == ""
