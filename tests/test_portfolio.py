import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"scripts"))
from common import percentile, reduction
from run_benchmark import policy, run
from validate_evidence import validate, validate_benchmark, validate_claim, EvidenceError
from generate_metrics import metrics

class MeasurementTests(unittest.TestCase):
    def test_reduction_and_regression(self):
        self.assertEqual(reduction(250, 200), 20)
        self.assertEqual(reduction(100, 120), -20)
        for a,b in ((0,1),(-1,1),(float("nan"),2),(1,-2),(1,float("inf"))):
            with self.assertRaises(ValueError): reduction(a,b)

    def test_quantiles(self):
        self.assertEqual(percentile([1,2,3,4,5], .95), 4.8)
        self.assertEqual(percentile([7], .99), 7)
        with self.assertRaises(ValueError): percentile([], .5)

    def test_debounce_and_reset(self):
        history = []
        self.assertEqual([policy(99,0,history) for _ in range(3)], ["no_action", "no_action", "scale_out"])
        self.assertEqual(policy(50,50,history), "no_action")
        self.assertEqual([policy(0,0,history) for _ in range(3)][-1], "scale_in")
        self.assertEqual(policy(0,99,[]), "no_action")

    def test_provenance_and_corruption(self):
        result = run(42, 20, 2)
        validate_benchmark(result)
        repeated = run(42, 20, 2)
        self.assertEqual(result["workload_sha256"], repeated["workload_sha256"])
        self.assertEqual(result["runs"][0]["actions"], repeated["runs"][0]["actions"])
        bad = copy.deepcopy(result)
        bad["runs"][0]["p95_ns"] = -1
        with self.assertRaises(EvidenceError): validate_benchmark(bad)

    def test_gates_and_attribution(self):
        self.assertTrue(validate())
        from unittest.mock import patch
        import validate_evidence as validator
        original_read = validator.read
        def unapproved(path):
            value = original_read(path)
            if path == "evidence/publication-review.yaml":
                value["approved"] = False
            return value
        with patch.object(validator, "read", side_effect=unapproved):
            with self.assertRaises(EvidenceError): validate(publication=True)
        self.assertEqual(metrics()["authored_commits"]["mustafa"]["count"], 2)
        self.assertEqual(metrics()["production_performance"], "Not measured")

    def test_verified_measurement_requires_provenance(self):
        claim = {"scope": "synthetic", "unit": "percent", "value": 20,
                 "status": "verified measurement", "source": "evidence/claims.json"}
        with self.assertRaises(EvidenceError): validate_claim(claim)

    def test_publication_checks_survive_python_optimization(self):
        import subprocess
        command = "import sys; sys.path.insert(0, 'scripts'); from validate_evidence import validate_claim; validate_claim({'scope':'x','unit':'ms','value':1,'source':'missing','status':'verified measurement'})"
        result = subprocess.run([sys.executable, "-O", "-c", command], cwd=Path(__file__).resolve().parents[1], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"EvidenceError", result.stderr)

    def test_pdf_generation(self):
        import tempfile
        from generate_reports import pdf
        try:
            import reportlab
            from pypdf import PdfReader
        except ImportError:
            self.skipTest("PDF dependencies are installed by the CI workflow")
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp)/"draft.pdf"
            pdf(dest, "Review draft", [("1. Scope", "Pending verification."), ("2. Evidence", "No production claim.")])
            reader = PdfReader(dest)
            text = "".join(page.extract_text() for page in reader.pages)
            self.assertIn("Pending verification", text)
            self.assertIn("Contents", text)
            self.assertGreaterEqual(len(reader.outline), 2)
            self.assertTrue(any(page.get("/Annots") for page in reader.pages))

    def test_report_sections_and_disclaimers(self):
        from generate_reports import sections
        result = sections()
        self.assertGreaterEqual(len(result), 19)
        self.assertTrue(any("pending" in text.lower() for _,text in result))

if __name__ == "__main__": unittest.main()
