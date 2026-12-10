"""Torch-free tests for the RLVR image-token probe scaffolding."""

import json

from habeas_model.rlvr_cli import batch_summary, image_token_metadata, install_probe


def test_batch_summary_counts_placeholders_per_row():
    row = batch_summary([[1, 99, 2, 99], [99, 3]], 99, (2, 3, 4), [[1, 2, 2]])
    assert row == {"len": [4, 2], "image_tokens": [2, 1],
                   "pixel_values": [2, 3, 4], "image_grid_thw": [[1, 2, 2]]}


class _Tensorish:
    def __init__(self, value):
        self.value = value
        self.shape = tuple(value.pop("_shape", [])) if isinstance(value, dict) else ()

    def tolist(self):
        return self.value


class _Model:
    def __init__(self):
        self.hooks = []

    def register_forward_pre_hook(self, hook, with_kwargs=False):
        assert with_kwargs is True
        self.hooks.append(hook)


class _Peftish:
    def __init__(self, base):
        self.base = base

    def get_base_model(self):
        return self.base


def test_install_probe_appends_limited_batch_rows(tmp_path):
    base = _Model()
    path = tmp_path / "probe.jsonl"
    install_probe(_Peftish(base), 99, str(path), 1)
    hook = base.hooks[0]
    ids = _Tensorish([[1, 99], [99, 99]])

    class Pixels:
        shape = (2, 3, 224, 224)

    hook(base, (), {"input_ids": ids, "pixel_values": Pixels(), "image_grid_thw": [[1, 2, 2]]})
    hook(base, (), {"input_ids": [[1]], "pixel_values": None, "image_grid_thw": None})
    lines = path.read_text().splitlines()
    assert len(lines) == 1
    row = json.loads(lines[0])
    assert row["image_tokens"] == [1, 2]
    assert row["pixel_values"] == [2, 3, 224, 224]
    assert row["image_grid_thw"] == [[1, 2, 2]]


def test_image_token_metadata_records_the_supplying_attribute():
    class Tokenizer:
        image_token = "<image>"

        def convert_tokens_to_ids(self, token):
            assert token == "<image>"
            return 99

    class Processor:
        tokenizer = Tokenizer()

    meta = image_token_metadata(Processor())
    assert meta == {"token": "<image>", "token_id": 99,
                    "source": "processor.tokenizer.image_token"}


def test_processor_placeholder_summary_uses_processor_rows_without_torch():
    from habeas_model.rlvr_cli import processor_placeholder_summary

    class Pixels:
        shape = (1, 3, 224, 224)

    class FakeProcessor:
        def apply_chat_template(self, prompt, **kwargs):
            assert kwargs["tokenize"] is True
            assert kwargs["add_generation_prompt"] is True
            assert kwargs["enable_thinking"] is False
            return {"input_ids": [1, 99, 2, 99], "pixel_values": Pixels(),
                    "image_grid_thw": [[1, 2, 2]]}

    record = {"task_id": "synthetic", "prompt": [{"role": "user", "content": "x"}],
              "images": ["not-a-real-image"], "chat_template_kwargs": {"enable_thinking": False}}
    row = processor_placeholder_summary(record, FakeProcessor(), 99)
    assert row["probe_stage"] == "processor"
    assert row["task_id"] == "synthetic"
    assert row["len"] == [4]
    assert row["image_tokens"] == [2]
    assert row["pixel_values"] == [1, 3, 224, 224]
    assert row["image_grid_thw"] == [[1, 2, 2]]
