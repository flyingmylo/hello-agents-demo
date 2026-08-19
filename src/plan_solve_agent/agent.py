from llm_client.main import HelloAgentsLLM

from .exector import Exector
from .planner import Planner


class PlanAndSolveAgent:
    """
    初始化智能体，同时创建规划器和执行器实例。
    """

    def __init__(self, llm_client: HelloAgentsLLM):
        self.llm_client: HelloAgentsLLM = llm_client
        self.planner: Planner = Planner(self.llm_client)
        self.executor: Exector = Exector(self.llm_client)

    def run(self, question: str):
        """
        运行智能体的完整流程：先规划，后执行
        """

        print(f"\n--- 开始处理问题 ---\n问题：{question}")

        plan = self.planner.plan(question)

        if not plan:
            print("\n--- 任务终止 ---\n 无法生成有效的行动计划")
            return

        final_answer = self.executor.execute(question, plan)

        print(f"\n--- 执行完成 ---\n最终答案：{final_answer}")


if __name__ == "__main__":
    llm_client = HelloAgentsLLM()
    agent  = PlanAndSolveAgent(llm_client)
    agent.run(
        "问题: 一个水果店周一卖出了15个苹果。周二卖出的苹果数量是周一的两倍。周三卖出的数量比周二少了5个。请问这三天总共卖出了多少个苹果？"
    )
