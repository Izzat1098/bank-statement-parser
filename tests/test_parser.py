from parser import Parser


def test_get_values():
    tests = [
        {"input": "123,456,789.12", "output": True},
        {"input": "89.12", "output": True},
        {"input": "123,4356,789.12", "output": False},
        {"input": "A89.12", "output": False},
    ]

    for test in tests:
        result = Parser.get_values([test["input"]])
        assert (result is not None) == test["output"]