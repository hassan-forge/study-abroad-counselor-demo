from app.config import Settings
from app.llm.base import CounselorModel


def build_model(settings: Settings) -> CounselorModel:
    if settings.llm_provider == "fake":
        from app.llm.fake_provider import FakeModel

        return FakeModel()

    from app.llm.openai_provider import OpenAIModel

    return OpenAIModel(settings)
