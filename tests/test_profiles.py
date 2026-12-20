from harness.gateway.profiles import ModelProfile, load_profiles, save_profile


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "profiles.json"
    save_profile(ModelProfile(name="a", provider="ollama", native_tools=True, gen_tps=9.5), path)
    save_profile(ModelProfile(name="b", provider="openai_compat"), path)
    loaded = load_profiles(path)
    assert set(loaded) == {"a", "b"}
    assert loaded["a"].native_tools is True
    assert loaded["a"].gen_tps == 9.5
    assert loaded["b"].native_tools is None


def test_load_missing_file_returns_empty(tmp_path):
    assert load_profiles(tmp_path / "nope.json") == {}