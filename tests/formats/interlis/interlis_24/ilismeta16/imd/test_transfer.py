import pytest

from ili2py.formats.interlis.interlis_24.ilismeta16.imd.transfer import (
    ImdHeader,
    Sender,
    UnsupportedImdError,
)


class TestSender:
    @pytest.mark.parametrize(
        "value, tool, version, snapshot",
        [
            (
                "ili2c-5.6.9-bf16026e83f2377153b2e818a4f3838f0a423722",
                "ili2c",
                (5, 6, 9),
                False,
            ),
            ("ili2c-5.6.10-SNAPSHOT-d93f7b79fda1452d", "ili2c", (5, 6, 10), True),
            ("ili2c-5.6.9", "ili2c", (5, 6, 9), False),
            # a sender which does not follow the pattern stays as it is
            ("some tool", "some tool", (), False),
            (None, "", (), False),
        ],
    )
    def test_parse(self, value, tool, version, snapshot):
        sender = Sender.parse(value)
        assert (sender.tool, sender.version, sender.snapshot) == (tool, version, snapshot)
        # the value of the header is kept as it is
        assert sender.value == value

    @pytest.mark.parametrize(
        "value, supported",
        [
            # ili2c from 5.6.9 on (D7), the IMDs of older ones are wrong
            ("ili2c-5.6.9-bf16026e83f2377153b2e818a4f3838f0a423722", True),
            ("ili2c-5.7.0-bf16026e83f2377153b2e818a4f3838f0a423722", True),
            ("ili2c-5.6.6-9f96fa4b9399f443f1e01386b05fb44aba2258d3", False),
            # a SNAPSHOT is older than the release of its version
            ("ili2c-5.6.9-SNAPSHOT-d93f7b79fda1452d279f038210425bf5e293c5dd", False),
            ("ili2c-5.6.10-SNAPSHOT-d93f7b79fda1452d279f038210425bf5e293c5dd", True),
            # any other sender is accepted, the content decides
            ("other-1.0", True),
            (None, True),
        ],
    )
    def test_is_supported(self, value, supported):
        assert Sender.parse(value).is_supported is supported


class TestImdHeader:
    def test_read(self, associations_imd):
        # the header tells the models of the transfer and the sender
        header = ImdHeader.read(associations_imd)
        assert header.models == ["IlisMeta16"]
        assert header.sender.is_ili2c

    def test_a_transfer_of_another_model_is_rejected(self, associations_xtf):
        # the data of the model, not the model itself
        with pytest.raises(UnsupportedImdError, match="no transfer of IlisMeta16"):
            ImdHeader.read(associations_xtf)

    def test_a_file_which_is_no_xtf_24_is_rejected(self, tmp_path):
        # anything else than an XTF 2.4 transfer has no header section of it
        other = tmp_path / "other.xml"
        other.write_text("<transfer><data/></transfer>", encoding="utf-8")
        with pytest.raises(UnsupportedImdError, match="no header section"):
            ImdHeader.read(other)
