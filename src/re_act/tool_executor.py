from collections.abc import Callable
from typing import TypedDict

from .search import search


class Tool(TypedDict):
    desc: str
    func: Callable[..., str]


class ToolExecutor:
    """
    一个工具执行器，负责管理和执行工具
    """

    def __init__(self):
        self.tools: dict[str, Tool] = {}

    def register_tool(self, name: str, desc: str, func: Callable[..., str]):
        """
        向工具箱注册一个工具
        """
        if name in self.tools:
            print(f"工具：{name} 已注册，将被覆盖")
        self.tools[name] = {"desc": desc, "func": func}
        print(f"工具 {name} 已注册。")

    def get_tool(self, name: str) -> Callable[..., str] | None:
        """
        根据名称获取一个工具的执行函数
        """
        tool = self.tools.get(name)
        if tool is None:
            return None
        return tool.get("func")

    def get_available_tools(self) -> str:
        """获取所有可调用的工具"""
        return "\n".join(
            [
                f"{name}: {info['desc']}"
                # 列表推导式
                for name, info in self.tools.items()
            ]
        )


if __name__ == "__main__":
    #  1. 初始化工具执行器
    tool_exector = ToolExecutor()

    # 2. 注册搜索工具
    tool_desc = "一个网页搜索引擎。当你需要回答关于时事、事实以及在你的知识库中找不到的信息时，应使用此工具。"
    tool_exector.register_tool("Search", tool_desc, search)

    # 3. 打印全部可用的工具
    print("\n--- 可用的工具 ---")
    print(tool_exector.get_available_tools())

    # 4. 智能体的 action 调用
    print("\n--- 执行 Action: Search['deepseek 最新版本是什么'] ---")
    tool_name = "Search"
    tool_input = "deepseek 最新版本是什么"
    tool_func = tool_exector.get_tool(tool_name)

    if tool_func:
        observation = tool_func(tool_input)
        print("--- 观察 (observation)---")
        print(observation)
    else:
        print(f"错误：未找到名为{tool_name}的工具。")
