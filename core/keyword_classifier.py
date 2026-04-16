"""
Keyword-based topic and keyword extractor — used as fallback when no LLM is available.
Matches Paper Espresso open-vocabulary approach but with a fixed taxonomy.
"""

TOPIC_KEYWORDS: dict[str, list[str]] = {
    "LLM Reasoning": ["reasoning", "chain-of-thought", "cot", "o1", "r1", "grpo", "rlvr", "math reasoning", "thinking", "inference-time"],
    "Vision-Language Models": ["vision-language", "vlm", "vla", "multimodal", "visual language", "image text", "clip", "visual reasoning"],
    "Reinforcement Learning": ["reinforcement learning", "rlhf", "reward model", "policy gradient", "dpo", "ppo", "grpo", "rl agent"],
    "Efficient Models": ["efficient", "distillation", "quantization", "pruning", "lora", "adapter", "mobile", "edge inference", "small model"],
    "Code Generation": ["code generation", "programming", "software engineering", "swe-bench", "code llm", "code synthesis"],
    "Agents & Tool Use": ["agent", "tool use", "function calling", "agentic", "autonomous agent", "multi-agent", "workflow"],
    "Diffusion & Generation": ["diffusion", "generative model", "image generation", "video generation", "text-to-image", "dit"],
    "RAG & Knowledge": ["retrieval", "rag", "knowledge base", "grounding", "hallucination", "fact verification", "semantic search", "vector search", "memory system", "verbatim storage", "conversation history"],
    "Safety & Alignment": ["safety", "alignment", "harmless", "jailbreak", "red teaming", "bias", "guardrail", "toxicity"],
    "Mixture of Experts": ["mixture of experts", "moe", "sparse model"],
    "3D & Robotics": ["3d", "robotics", "embodied", "navigation", "manipulation", "nerf", "gaussian splatting"],
    "Audio & Speech": ["audio", "speech", "voice", "text-to-speech", "asr", "speech recognition"],
    "Long Context": ["long context", "long-range", "context window", "extended context"],
    "Medical & Science": ["medical", "biology", "protein", "drug discovery", "clinical", "genomic"],
    "Scaling & Architecture": ["scaling", "transformer", "attention mechanism", "ssm", "mamba", "architecture"],
    "Video Understanding": ["video understanding", "temporal", "video reasoning", "action recognition"],
    # Benchmarks: only strong phrases — bare "benchmark" excluded to avoid false positives
    # (many READMEs mention benchmarks just to show performance numbers)
    "Benchmarks & Evaluation": ["benchmark suite", "evaluation framework", "evaluation harness", "leaderboard", "test suite"],
}

# GitHub topic tag → taxonomy (for repos with official tags — highest priority signal)
_GH_TAG_TO_TOPIC: dict[str, str] = {
    "rag": "RAG & Knowledge",
    "retrieval": "RAG & Knowledge",
    "vector-database": "RAG & Knowledge",
    "chromadb": "RAG & Knowledge",
    "memory": "RAG & Knowledge",
    "knowledge-base": "RAG & Knowledge",
    "semantic-search": "RAG & Knowledge",
    "agent": "Agents & Tool Use",
    "multi-agent": "Agents & Tool Use",
    "ai-agent": "Agents & Tool Use",
    "autonomous-agent": "Agents & Tool Use",
    "function-calling": "Agents & Tool Use",
    "agentic": "Agents & Tool Use",
    "reasoning": "LLM Reasoning",
    "chain-of-thought": "LLM Reasoning",
    "vision-language": "Vision-Language Models",
    "multimodal": "Vision-Language Models",
    "vlm": "Vision-Language Models",
    "rlhf": "Reinforcement Learning",
    "dpo": "Reinforcement Learning",
    "reinforcement-learning": "Reinforcement Learning",
    "quantization": "Efficient Models",
    "lora": "Efficient Models",
    "fine-tuning": "Efficient Models",
    "peft": "Efficient Models",
    "code-generation": "Code Generation",
    "coding-assistant": "Code Generation",
    "diffusion": "Diffusion & Generation",
    "image-generation": "Diffusion & Generation",
    "text-to-image": "Diffusion & Generation",
    "benchmark": "Benchmarks & Evaluation",
    "evaluation": "Benchmarks & Evaluation",
    "leaderboard": "Benchmarks & Evaluation",
    "alignment": "Safety & Alignment",
    "safety": "Safety & Alignment",
    "moe": "Mixture of Experts",
    "long-context": "Long Context",
    "scaling": "Scaling & Architecture",
}

KEYWORD_PATTERNS: dict[str, list[str]] = {
    "GRPO": ["grpo"],
    "LoRA": ["lora"],
    "RAG": ["rag"],
    "RLHF": ["rlhf"],
    "DPO": ["dpo"],
    "MoE": ["mixture of experts", "moe"],
    "VLM": ["vision-language model", "vlm"],
    "Diffusion": ["diffusion model"],
    "Chain-of-Thought": ["chain of thought", "cot"],
    "RL": ["reinforcement learning"],
    "SFT": ["supervised fine-tuning", "sft"],
    "PEFT": ["parameter-efficient", "peft"],
    "ChromaDB": ["chromadb"],
    "Vector Search": ["vector search", "semantic search"],
    "Memory": ["memory system", "conversation history", "verbatim storage"],
}


def classify_topics(
    title: str,
    abstract: str,
    github_tags: list[str] | None = None,
) -> list[str]:
    """
    Return up to 3 topic labels with priority:
    1. GitHub official topic tags (most reliable for repos)
    2. Title-level keyword match (strong signal)
    3. Abstract/README body match — "Benchmarks & Evaluation" excluded here
       to avoid false positives from repos that only mention benchmarks as metrics.
    """
    topics: list[str] = []

    # 1. GitHub official tags
    if github_tags:
        for tag in github_tags:
            mapped = _GH_TAG_TO_TOPIC.get(tag.lower())
            if mapped and mapped not in topics:
                topics.append(mapped)
            if len(topics) >= 3:
                return topics

    # 2. Title match
    title_lower = title.lower()
    for topic, kws in TOPIC_KEYWORDS.items():
        if topic not in topics and any(kw in title_lower for kw in kws):
            topics.append(topic)
        if len(topics) >= 3:
            return topics

    # 3. Abstract/README body match (skip Benchmarks to avoid false positives)
    abstract_lower = abstract.lower()
    for topic, kws in TOPIC_KEYWORDS.items():
        if topic == "Benchmarks & Evaluation":
            continue
        if topic not in topics and any(kw in abstract_lower for kw in kws):
            topics.append(topic)
        if len(topics) >= 3:
            return topics

    return topics[:3] if topics else ["Other"]


def extract_keywords(title: str, abstract: str) -> list[str]:
    """Return up to 6 canonical technical keywords."""
    text = (title + " " + abstract).lower()
    return [
        kw
        for kw, patterns in KEYWORD_PATTERNS.items()
        if any(p in text for p in patterns)
    ][:6]
