def test_convert_cleared_storage_bytes_to_signed_int(get_contract):
    code = """
b: Bytes[32]

@external
def f(payload: Bytes[32]) -> int8:
    self.b = payload
    self.b = b""
    return convert(self.b, int8)
    """
    c = get_contract(code)
    assert c.f(b"\xff") == 0
