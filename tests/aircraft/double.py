"""A short Python program that stands in for XFOIL or AVL in a test, and starts by its path like the real one."""
import os
import sys


def double(path, source):
    """Write it, and give the path to start. Windows starts no Python file by its path, so there a command file starts it."""
    if os.name == 'nt':
        script = path.with_name(path.name + '.py')
        script.write_text(source, encoding='utf-8')
        path = path.with_name(path.name + '.cmd')
        path.write_text(f'@"{sys.executable}" "{script}"\n', encoding='utf-8')
    else:
        path.write_text('#!' + sys.executable + '\n' + source, encoding='utf-8')
        path.chmod(0o755)
    return path
