from backend.services.sources import load_sources


def test_default_sources_are_real_public_urls():
    sources = load_sources()
    assert sources
    assert all(target.url and "example.com" not in target.url for source in sources for target in source.targets)
