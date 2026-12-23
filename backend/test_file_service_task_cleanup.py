import asyncio
import sys
import types
import unittest
from types import SimpleNamespace


# Logger-Abhängigkeit ebenfalls isolieren.
logger_module = types.ModuleType("app.core.logger")
logger_module.logger = types.SimpleNamespace(
    error=lambda *args, **kwargs: None,
    info=lambda *args, **kwargs: None,
    warning=lambda *args, **kwargs: None,
    debug=lambda *args, **kwargs: None,
)
sys.modules["app.core.logger"] = logger_module

# LangChain-Abhängigkeiten für diesen isolierten Test ersetzen.
llm_module = types.ModuleType("app.core.llm")
llm_module.get_llm = lambda *args, **kwargs: None
llm_module.get_time_instructions = lambda: ""
sys.modules["app.core.llm"] = llm_module

messages_module = types.ModuleType("langchain_core.messages")


class FakeMessage:
    def __init__(self, content):
        self.content = content


messages_module.SystemMessage = FakeMessage
messages_module.HumanMessage = FakeMessage

langchain_core_module = types.ModuleType("langchain_core")
langchain_core_module.messages = messages_module

sys.modules["langchain_core"] = langchain_core_module
sys.modules["langchain_core.messages"] = messages_module


from app.services.file_service import LLMExtractionService


class BlockingLLM:
    def __init__(self):
        self.waiting = asyncio.Event()
        self.release = asyncio.Event()
        self.producer_task = None

    async def astream(self, messages):
        self.producer_task = asyncio.current_task()

        yield SimpleNamespace(content="partial")

        self.waiting.set()
        await self.release.wait()

        yield SimpleNamespace(content="finished")


class TaskCleanupTests(unittest.IsolatedAsyncioTestCase):
    async def test_closes_producer_tasks_when_generator_is_closed(self):
        llm = BlockingLLM()

        service = LLMExtractionService.__new__(LLMExtractionService)
        service.llm = llm
        service.chunk_size = 20000

        generator = service.extract_and_summarize("Test document")

        try:
            first_result = await anext(generator)
            self.assertEqual(first_result["status"], "running")

            await asyncio.wait_for(llm.waiting.wait(), timeout=2)

            producer_task = llm.producer_task
            self.assertIsNotNone(producer_task)

            await generator.aclose()

            self.assertTrue(
                producer_task.done(),
                "Producer task is still running after generator closure"
            )
        finally:
            await generator.aclose()

            if llm.producer_task and not llm.producer_task.done():
                llm.producer_task.cancel()
                await asyncio.gather(
                    llm.producer_task,
                    return_exceptions=True
                )


if __name__ == "__main__":
    unittest.main()
