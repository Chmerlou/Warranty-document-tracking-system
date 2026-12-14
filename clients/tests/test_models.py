"""Тесты модели клиента и обратной связи с документами."""


def test_client_has_readable_name_and_reverse_documents(
    client_record,
    warranty_document,
):
    assert str(client_record) == "Тестовый клиент"
    assert list(client_record.warranty_documents.all()) == [warranty_document]
