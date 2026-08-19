import os

from dotenv import load_dotenv
from openai import OpenAI
from openai.types.chat import ChatCompletionMessageParam  # 注意这行

# 加载 .env 文件中的环境变量

_ = load_dotenv()


class HelloAgentsLLM:
    """
    为 "Hello Agents" 定制的 LLM 客户端。
    用于调用任何兼容 OpenAI 接口的服务，并默认使用流式响应。
    """

    def __init__(
        self,
        model: str | None = None,
        apiKey: str | None = None,
        baseUrl: str | None = None,
        timeout: int | None = None,
    ):
        model = model or os.getenv("LLM_MODEL_ID")
        apiKey = apiKey or os.getenv("LLM_API_KEY")
        baseUrl = baseUrl or os.getenv("LLM_BASE_URL")
        timeout = timeout or int(os.getenv("LLM_TIMEOUT", "60"))

        if not all([model, apiKey, baseUrl]):
            raise ValueError(
                "模型 ID、API 密钥和服务地址必须被提供或在 .env 文件中定义。"
            )

        # assert 先执行 → 类型系统知道 model/apiKey/baseUrl 一定是非空 str
        assert model is not None
        assert apiKey is not None
        assert baseUrl is not None

        self.model: str = model
        self.client: OpenAI = OpenAI(api_key=apiKey, base_url=baseUrl, timeout=timeout)

    def think(
        self, messages: list[ChatCompletionMessageParam], temperature: float = 0
    ) -> str | None:
        """
        调用语言大模型进行思考，并返回其响应。
        """
        print(f"🧠 正在调用 {self.model} 模型...")

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                stream=True,
            )

            # 处理流式响应
            print("✅ 大语言模型响应成功：")
            collect_content: list[str] = []
            for chunk in response:
                if not chunk.choices:
                    continue
                content = chunk.choices[0].delta.content or ""

                print(content, end="", flush=True)
                collect_content.append(content)
            print()  # 流式输出结束后换行
            return "".join(collect_content)

        except ValueError as e:
            print(f"调用 LLM API 时发生错误：{e}")
            return None


# --- 客户端使用示例 ---

if __name__ == "__main__":
    try:
        llmClient = HelloAgentsLLM()
        exampleMessages: list[ChatCompletionMessageParam] = [
            {
                "role": "system",
                "content": "You are a helpful assistant that writes Python code.",
            },
            {"role": "user", "content": "hi"},
        ]

        print("--- 调用 LLM ---")
        responseText = llmClient.think(exampleMessages)
        if responseText:
            print("\n\n --- 完整模型响应 ---")
            print(responseText)

    except ValueError as e:
        print(e)
