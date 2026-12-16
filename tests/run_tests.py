import glob
import os
import subprocess
import sys
import unittest


def run_unit_tests():
    print("=== 1. PYTHON BIRIM TESTLERI (UNIT TESTS) ===")
    loader = unittest.TestLoader()
    suite = loader.discover("tests", pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return result.wasSuccessful()


def run_vole_program_tests():
    print("\n=== 2. VOLE MAKINE DILI PROGRAM TESTLERI ===")
    all_txt = sorted(glob.glob(os.path.join("tests", "*.txt")))
    test_files = [f for f in all_txt if not f.endswith("_expected.txt")]

    if not test_files:
        print("tests/ klasorunde calistirilacak .txt test dosyasi bulunamadi.")
        return True

    passed = 0
    failed = 0

    for test_file in test_files:
        expected_file = test_file.replace(".txt", "_expected.txt")
        if not os.path.exists(expected_file):
            expected_file = test_file.replace(".txt", ".expected")

        print(f"\n[TEST] {test_file} calistiriliyor...")
        try:
            proc = subprocess.run(
                [sys.executable, "vole.py", test_file],
                capture_output=True,
                text=True,
                timeout=5
            )
            actual_out = proc.stdout.strip()

            if proc.returncode == 2:
                print(f"  -> HATA (Exit Code 2): {proc.stderr.strip()}")
                failed += 1
                continue

            if os.path.exists(expected_file):
                with open(expected_file, "r", encoding="utf-8") as f:
                    expected_out = f.read().strip()

                if actual_out == expected_out:
                    print("  -> BASARILI (Beklenen cikti ile birebir eslesti)")
                    passed += 1
                else:
                    print("  -> BASARISIZ (Cikti uyusmuyor!)")
                    print(f"     Beklenen:\n{expected_out}\n     Gelen:\n{actual_out}")
                    failed += 1
            else:
                print("  -> BASARILI (Expected dosyasi yok, program tamamlandi)")
                passed += 1

        except Exception as e:
            print(f"  -> BEKLENMEYEN COKME: {e}")
            failed += 1

    print(f"\n--- OZET: {passed} Basarili, {failed} Basarisiz (Toplam {len(test_files)}) ---")
    return failed == 0


if __name__ == "__main__":
    unit_ok = run_unit_tests()
    vole_ok = run_vole_program_tests()

    if unit_ok and vole_ok:
        sys.exit(0)
    else:
        sys.exit(1)
