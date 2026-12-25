#!/usr/bin/env python3
"""Runner stdlib : fonctions test_* (style pytest, sans pytest) + TestCase.
Usage: run_tests.py [fichiers...]  (défaut: tests/test_*.py ui/test_*.py)
Affiche une ligne par suite + détail des échecs. Exit 1 si échec."""
import importlib.util, inspect, sys, time, traceback, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "ui"))
sys.path.insert(0, str(ROOT / "tests"))

def load(path):
    name = "t_" + path.stem + "_" + str(abs(hash(str(path))) % 99999)
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

files = [Path(a).resolve() for a in sys.argv[1:]] or \
    sorted((ROOT / "tests").glob("test_*.py")) + [ROOT / "ui/test_shadowx_ui.py"]
total = passed = 0; failures = []
for f in files:
    t0 = time.time(); n = ok = 0; fails = []
    try:
        mod = load(f)
    except unittest.SkipTest as e:
        print(f"SKIPPÉ {f.relative_to(ROOT)}: {e}"); continue
    except Exception:
        print(f"{f.name}: IMPORT ÉCHEC"); traceback.print_exc(); failures.append((f.name, "import")); continue
    # fonctions test_* sans argument (fixtures pytest non supportées -> signalées)
    for name, fn in sorted(vars(mod).items()):
        if name.startswith("test_") and callable(fn) and not inspect.isclass(fn):
            params = inspect.signature(fn).parameters
            if params and not all(p.default is not inspect.Parameter.empty
                                  for p in params.values()):
                fails.append((name, "fixture/argument non supporté par runner stdlib")); n += 1; continue
            n += 1
            try:
                fn(); ok += 1
            except Exception as e:
                fails.append((name, f"{type(e).__name__}: {e}"))
    # classes TestCase
    for name, cls in sorted(vars(mod).items()):
        if inspect.isclass(cls) and issubclass(cls, unittest.TestCase) and cls is not unittest.TestCase:
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(cls)
            n += suite.countTestCases()
            import io
            res = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
            ok += res.testsRun - len(res.failures) - len(res.errors)
            for tc, tb in res.failures + res.errors:
                fails.append((str(tc), tb.strip().splitlines()[-1] if tb.strip() else "?"))
    total += n; passed += ok
    status = "VERT" if not fails else "ROUGE"
    print(f"{status} {f.relative_to(ROOT)}: {ok}/{n} ({time.time()-t0:.1f}s)")
    for name, err in fails:
        print(f"    ✗ {name}: {err[:300]}"); failures.append((f.name, name))
print(f"TOTAL: {passed}/{total} tests, {len(failures)} échec(s)")
sys.exit(1 if failures else 0)
