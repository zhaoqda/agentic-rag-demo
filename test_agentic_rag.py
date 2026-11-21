import json
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from agentic_rag import answer_document_agentic
from documents import text_document
from send_preview import PreviewFlow, PreviewRequired

ROOT = Path(__file__).parent

DOC = text_document("""应急借机资格：只有正式员工在设备故障且无法当日修复时，才能申请应急借机。外包人员、实习生和访客不适用应急借机政策，也不得以他人名义代为提出申请。申请资格由资产管理员在受理时核对，发现资格不符的，受理人应当场说明原因并退回申请，不需要进入后续审批环节，也不需要补充任何附加材料。资格核对记录由资产管理员留存一年备查，本人可在五个工作日内对退回决定提出复核请求，复核由资产主管负责，复核结论以书面形式告知申请人并抄送行政专员存档备查。资格条款的修订须经资产主管和工会代表共同签署后生效。

申请材料与期限：应急借机申请须同时附维修工单和直属主管确认，审批人为资产管理员。应急借机最长五个工作日，从设备领用次日起算。材料不齐的申请不予受理；维修工单须注明设备编号、故障现象和报修时间，直属主管确认可以是系统审批记录或签字的纸质单据，复印件不作为受理依据。审批通过后由库房发放备用设备，领用人应当场核对设备型号、配件和外观，发放记录同时抄送行政专员备案，设备借用期间的日常保养由领用人负责，保养记录随机抽查。

日常盘点要求：库房每月末对备用设备进行盘点，核对借用台账与实际库存。盘点差异由资产管理员在一个工作日内说明原因，连续两个月出现差异的，盘点频次改为每周一次。盘点记录保存两年，接受部门抽查；盘点期间暂停非紧急借用，紧急情况由资产主管单独审批并事后补录。盘点发现标签脱落的，库房应当场更换并登记；备用设备低于安全库存时，行政专员负责补充采购并更新台账备注，采购周期一般不超过一个月。

归还验收规则：借用设备到期前须归还，归还时库房核对设备编号、配件数量和外观状况，发现损坏的按资产管理办法另行登记处理，归还记录同步更新到借用台账，台账每月与财务折旧明细核对一次，核对差异由库房主管复核签字。逾期未归还的，资产管理员暂停该员工后续借用资格，并通知直属主管协助催还。确需延期归还的，须在原期限届满前由部门负责人批准，延期归还仅允许一次，最长两个工作日。

办公用品领用说明：各部门每月固定日期汇总办公用品需求，由行政专员统一采购分发。领用登记表用于成本核算，不影响个人绩效评定。低值易耗品无需审批，超过限额的耐用物品须经部门负责人同意后登记，跨部门借用参照资产管理办法另行登记备案，年末统一盘点核销。临时性需求可以走加急通道，由行政专员在两个工作日内反馈是否有库存，缺货项目列入下次集中采购清单，加急申请由部门联络人汇总提出。

茶水间管理说明：茶水间饮品仅供当班员工取用，咖啡豆和茶叶由行政部门每周补充一次。自行携带的饮品容器应当标注姓名，冰箱内物品每周五清理一次，过期未取走的统一处理不再另行通知。茶水间设备故障向后勤报修，日常使用不需要登记；晚间加班时段茶水间照常开放，食材临期统一由行政部门下架处理，每月末统计消耗量用于下月采购参考，统计结果在公告栏公示三天。""", "制度.txt")

QUESTION = "申请应急借机要交什么材料，谁审批，能借多久"
INSUFFICIENT = json.dumps({"answerable": False, "claims": [], "reason_code": "insufficient_evidence"})


def covered():
    return json.dumps({"covered": True})


def uncovered(*queries, missing="缺少延期归还条件"):
    return json.dumps({"covered": False, "missing": missing, "queries": list(queries)})


class AgenticRagTests(unittest.TestCase):
    def test_supplement_merges_new_evidence_into_bounded_pool(self):
        caller = Mock(side_effect=[
            uncovered("应急借机 延期归还 批准"),
            covered(),
            json.dumps({"answerable": True, "claims": [
                {"text": "延期归还须由部门负责人批准，仅允许一次，最长两个工作日。",
                 "source_id": 1, "quote": "延期归还仅允许一次"},
                {"text": "只有正式员工在设备故障无法当日修复时才能申请。",
                 "source_id": 3, "quote": "只有正式员工在设备故障且无法当日修复时"}]}),
        ])
        result = answer_document_agentic(DOC, QUESTION, model_call=caller)
        self.assertEqual([c.args[1] for c in caller.call_args_list],
                         ["evidence", "evidence", "answer"])
        trace = result.agentic_trace
        self.assertEqual(trace["stop_reason"], "sufficient")
        self.assertEqual(trace["supplements_used"], 1)
        self.assertEqual([e["supplement"] for e in trace["events"]], [False, True])
        self.assertEqual(trace["events"][1]["query"], "应急借机 延期归还 批准")
        self.assertEqual(trace["events"][1]["added"], 2)
        self.assertEqual(len(trace["pool_texts"]), 3)
        self.assertIn("延期归还仅允许一次", trace["pool_texts"][0])
        self.assertEqual(result.status, "answered")
        self.assertIn("[来源1]", result.answer)

    def test_supplement_budget_is_two_and_still_answers(self):
        caller = Mock(side_effect=[
            uncovered("设备归还"), uncovered("延期归还"), uncovered("批准流程"),
            INSUFFICIENT,
        ])
        result = answer_document_agentic(DOC, QUESTION, model_call=caller)
        self.assertEqual([c.args[1] for c in caller.call_args_list],
                         ["evidence", "evidence", "evidence", "answer"])
        trace = result.agentic_trace
        self.assertEqual(trace["supplements_used"], 2)
        self.assertEqual(len(trace["events"]), 4)
        self.assertEqual(trace["stop_reason"], "budget_exhausted")
        self.assertEqual(result.status, "insufficient")

    def test_duplicate_or_absent_queries_stop_before_supplementing(self):
        for verdict, expected in [
            (uncovered(QUESTION), "duplicate_query"),
            (uncovered(), "still_insufficient"),
        ]:
            with self.subTest(expected=expected):
                caller = Mock(side_effect=[verdict, INSUFFICIENT])
                result = answer_document_agentic(DOC, QUESTION, model_call=caller)
                self.assertEqual([c.args[1] for c in caller.call_args_list],
                                 ["evidence", "answer"])
                self.assertEqual(result.agentic_trace["stop_reason"], expected)
                self.assertEqual(result.agentic_trace["supplements_used"], 0)
                self.assertEqual(result.status, "insufficient")

    def test_empty_supplement_falls_back_to_missing_description(self):
        caller = Mock(side_effect=[
            uncovered("zxqw 补检词组", missing="缺少延期归还批准条件"),
            covered(),
            json.dumps({"answerable": True, "claims": [
                {"text": "延期归还须部门负责人批准，仅允许一次，最长两个工作日。",
                 "source_id": 1, "quote": "延期归还仅允许一次"}]}),
        ])
        result = answer_document_agentic(DOC, QUESTION, model_call=caller)
        trace = result.agentic_trace
        self.assertEqual(trace["supplements_used"], 1)
        self.assertEqual(len(trace["events"]), 3)
        self.assertEqual(trace["events"][1]["added"], 0)
        self.assertEqual(trace["events"][2]["query"], "缺少延期归还批准条件")
        self.assertGreater(trace["events"][2]["added"], 0)
        self.assertEqual(trace["stop_reason"], "sufficient")
        self.assertEqual(result.status, "answered")

    def test_per_send_preview_confirms_judgment_and_answer_separately(self):
        flow = PreviewFlow(QUESTION, ("doc", "service"), 0)
        sender = Mock(side_effect=[covered(), json.dumps(
            {"answerable": True, "claims": [{"text": "须附维修工单和直属主管确认。",
                                            "source_id": 2, "quote": "维修工单和直属主管确认"}]})])
        caller = lambda prompt, phase, chunks: flow.call(prompt, phase, chunks, sender)
        with self.assertRaises(PreviewRequired):
            answer_document_agentic(DOC, QUESTION, model_call=caller)
        self.assertEqual(flow.pending["phase"], "evidence")
        sender.assert_not_called()
        flow.approve(); flow.begin()
        with self.assertRaises(PreviewRequired):
            answer_document_agentic(DOC, QUESTION, model_call=caller)
        self.assertEqual(flow.pending["phase"], "answer")
        self.assertEqual(sender.call_count, 1)
        flow.approve(); flow.begin()
        result = answer_document_agentic(DOC, QUESTION, model_call=caller)
        self.assertEqual(sender.call_count, 2)
        self.assertEqual([c.args[1] for c in sender.call_args_list], ["evidence", "answer"])
        self.assertEqual(result.status, "answered")

    def test_agentic_evaluation_records_final_pool_evidence(self):
        from evaluation.run import evaluate
        from test_model_services import response, service
        answers = [response(covered()), response(json.dumps(
            {"answerable": True, "claims": [{"text": "不会直接作废，须向财务主管说明原因并获补交批准。",
                                            "source_id": 1, "quote": "超过期限不自动作废"}]}))]
        with patch('evaluation.run.load_services', return_value=[service()]), \
                patch.dict(os.environ, {'TEST_SERVICE_KEY': 'key'}), \
                patch('model_services.requests.post', side_effect=answers) as post:
            report = evaluate(answers=True, service_id='a', allow_model_send=True, limit=1,
                              dataset_path=ROOT / 'evaluation/trust_regression_cases.json',
                              source_limit=3, agentic=True)
        self.assertTrue(report['agentic'])
        row = report['cases'][0]
        self.assertEqual(row['agentic_stop_reason'], 'sufficient')
        self.assertEqual(row['supplements_used'], 0)
        self.assertTrue(row['final_pool_evidence'])
        self.assertEqual(row['call_count'], 2)
        self.assertEqual(post.call_count, 2)
        self.assertEqual(report['summary']['final_pool_evidence_hits'], 1)


if __name__ == '__main__':
    unittest.main()
