import json
import unittest
from mini import FixtureAgent, compare, validate, execute, evaluate, PUBLIC

class HarnessTests(unittest.TestCase):
    def test_fixture_comparison(self):
        result = compare(FixtureAgent())
        self.assertLess(result["baseline"]["public_passed"], len(PUBLIC))
        self.assertEqual(result["harness"]["public_passed"], len(PUBLIC))
        self.assertEqual(result["harness"]["holdout"]["passed"], result["harness"]["holdout"]["total"])
        self.assertEqual(result["model_calls"], 2)
        self.assertEqual(result["baseline"]["attempts"][0], result["harness"]["attempts"][0])

    def test_guardrail(self):
        for raw in ('{"steps":["shell"]}', '{"steps":[]}', '{"steps":[{}]}', 'invalid',
                    '{"steps":["lower"],"extra":true}',
                    json.dumps({"steps": ["lower"] * 7})):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                validate(raw)

    def test_blocks_and_retries(self):
        class Agent:
            def propose(self, feedback):
                return '{"steps":["shell"]}' if not feedback else '{"steps":["ascii","lower","non_alnum_to_dash","trim_dash"]}'
        result = compare(Agent())
        self.assertEqual(result["baseline"]["attempts"][0]["status"], "blocked")
        self.assertTrue(result["baseline"]["holdout"]["not_executed"])
        self.assertTrue(result["harness"]["accepted"])

    def test_retry_limit(self):
        result = compare(FixtureAgent(), max_attempts=1)
        self.assertFalse(result["harness"]["accepted"])
        self.assertEqual(result["model_calls"], 1)

    def test_no_holdout_in_feedback(self):
        class Agent:
            def propose(self, feedback):
                if feedback:
                    self.feedback = feedback
                return '{"steps":["lower"]}'
        agent = Agent()
        compare(agent, max_attempts=2)
        self.assertNotIn("Café com Açúcar", str(agent.feedback))

    def test_good_pipeline(self):
        self.assertEqual(execute(["ascii", "lower", "non_alnum_to_dash", "trim_dash"], "  Olá!  "), "ola")
        self.assertEqual(evaluate(["ascii", "lower", "non_alnum_to_dash", "trim_dash"], PUBLIC)["passed"], len(PUBLIC))

    def test_attempt_limit_validation(self):
        for value in (0, 11):
            with self.assertRaises(ValueError):
                compare(FixtureAgent(), value)

if __name__ == "__main__":
    unittest.main()
