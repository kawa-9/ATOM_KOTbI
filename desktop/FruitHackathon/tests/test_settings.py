from fruit_app.settings import Settings, SettingsStore


def test_settings_round_trip_and_corruption(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    store.save(Settings(.8, "real", "none"))
    assert store.load() == Settings(.8, "real", "none")
    store.path.write_text('{"confidence_threshold": "broken"}', encoding="utf-8")
    assert store.load() == Settings()
    assert store.load_warning
