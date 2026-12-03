from .compatible import CompatibleProvider
from .deepseek import DeepSeekProvider


def create_provider(profile, **options):
    from ..trial import ID, TrialProvider
    if profile["profileId"]==ID:return TrialProvider(profile,**options)
    return (DeepSeekProvider if profile["adapter"] == "deepseek-chat" else CompatibleProvider)(profile, **options)
