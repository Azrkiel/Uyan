"""What the tests with the real XFOIL share."""
import pytest

ELF_MAGIC = b'\x7fELF'


@pytest.fixture
def native_xfoil():
    """Skip unless UYAN_XFOIL_BIN resolves to the real natively built XFOIL.

    tests/air/mock_xfoil, a Python script emulating a NACA 0012 polar, resolves but
    cannot produce the XFOIL 6.99 header, coordinate-airfoil or panel output
    these tests require. A compiled executable (ELF) is the capability check
    a script cannot satisfy. Build: python tools/native/build.py
    """
    from uyan.aircraft.aero.native import NativeFailure, resolve
    try:
        path, _ = resolve('xfoil')
    except NativeFailure:
        pytest.skip('Native XFOIL executable not selected')
    with path.open('rb') as stream:
        if stream.read(4) != ELF_MAGIC:
            pytest.skip('UYAN_XFOIL_BIN is a script/mock, not the natively built XFOIL '
                        '(tools/native/build.py)')
