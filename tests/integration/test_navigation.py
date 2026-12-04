import re

import pytest


@pytest.mark.parametrize("account", ["pacient.a", "metge.a"])
def test_six_entries_and_common_navigation(client, login, account):
    """CA-M0-04 parcial: W1/W16 i estats honestos sense dades mèdiques inventades."""
    login(account)
    response = client.get("/")
    text = response.get_data(as_text=True)
    for title in ("Contactes", "Missatges", "Videotrucades", "Salut", "Medicació", "Activitats"):
        assert f"<h3>{title}</h3>" in text
    assert text.count("Pròximament") == 4
    assert text.count("Previst per a V1") == 2
    assert text.count("Encara no operatiu") == 2
    for path in ("/", "/profile", "/notices"):
        html = client.get(path).get_data(as_text=True)
        assert 'lang="ca"' in html and "Navegació principal" in html
        assert 'aria-current="page"' in html and 'href="#main"' in html
        assert "https://" not in html  # Recursos frontend exclusivament locals.
    assert "encara no hi ha un servei" in client.get("/notices").get_data(as_text=True)
    for path in re.findall(r'(?:src|href)="(/static/[^"]+)"', text):
        asset = client.get(path)
        assert asset.status_code == 200 and len(asset.data) > 20
    for path in ("/health", "/medication", "/medical"):
        assert client.get(path).status_code == 404
