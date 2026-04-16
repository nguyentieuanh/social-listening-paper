"""
Streamlit UI — for internal demo/debug only.
Run: streamlit run app/ui.py
"""

from datetime import date

import streamlit as st

st.set_page_config(page_title="Phân tích xu hướng AI Paper", layout="wide")
st.title("🔬 Phân tích xu hướng AI Paper")
st.caption("Dựa trên dữ liệu HuggingFace Daily Papers · Paper Espresso (Du et al., 2026)")

# ── Từ điển giải thích ────────────────────────────────────────────────────────

_LIFECYCLE_INFO = {
    "innovation_trigger": (
        "🌱 Khởi phát",
        "Chủ đề mới xuất hiện, số lượng paper còn ít (< 200), "
        "hoặc đang trong 8 tháng đầu hoạt động. Rủi ro cao, tiềm năng lớn.",
    ),
    "peak_of_inflated_expectations": (
        "🚀 Đỉnh kỳ vọng",
        "Lượng paper tăng mạnh, cộng đồng quan tâm cao. "
        "Đây là giai đoạn 'hype' — kết quả thực tế chưa được kiểm chứng.",
    ),
    "trough_of_disillusionment": (
        "📉 Đáy thất vọng",
        "Lượng paper giảm rõ rệt sau đỉnh, cộng đồng mất hứng thú. "
        "Những ứng dụng thực tế bắt đầu lộ ra giới hạn.",
    ),
    "slope_of_enlightenment": (
        "📈 Phục hồi",
        "Sau giai đoạn thất vọng, số paper bắt đầu tăng trở lại nhờ "
        "các nghiên cứu thực dụng, ứng dụng cụ thể.",
    ),
    "plateau_of_productivity": (
        "🏔️ Ổn định",
        "Chủ đề đã được áp dụng rộng rãi, tốc độ tăng trưởng ổn định, "
        "không còn biến động lớn.",
    ),
}

_TOPIC_INFO = {
    "LLM Reasoning": (
        "Suy luận LLM",
        "Nghiên cứu về khả năng suy luận của LLM: chain-of-thought, "
        "toán học, lập luận nhiều bước (GRPO, o1, R1...).",
    ),
    "Vision-Language Models": (
        "Thị giác–Ngôn ngữ",
        "Mô hình kết hợp hình ảnh và văn bản (VLM, VLA, CLIP, "
        "multimodal reasoning).",
    ),
    "Reinforcement Learning": (
        "Học tăng cường",
        "Huấn luyện mô hình qua phần thưởng: RLHF, DPO, PPO, GRPO, "
        "reward model.",
    ),
    "Efficient Models": (
        "Mô hình Hiệu quả",
        "Tối ưu chi phí tính toán: LoRA, quantization, pruning, "
        "distillation, mô hình nhỏ cho thiết bị edge.",
    ),
    "Code Generation": (
        "Sinh mã",
        "LLM viết code, debug, giải quyết bài toán lập trình "
        "(SWE-bench, code synthesis).",
    ),
    "Agents & Tool Use": (
        "Agent & Công cụ",
        "AI tự chủ gọi công cụ, lập kế hoạch và thực thi tác vụ "
        "nhiều bước (multi-agent, function calling).",
    ),
    "Diffusion & Generation": (
        "Diffusion & Sinh nội dung",
        "Tạo ảnh, video, âm thanh từ văn bản hoặc dữ liệu "
        "(Stable Diffusion, SORA, DiT...).",
    ),
    "RAG & Knowledge": (
        "RAG & Tri thức",
        "Tăng cường LLM bằng tìm kiếm tài liệu (Retrieval-Augmented "
        "Generation), giảm hallucination.",
    ),
    "Safety & Alignment": (
        "An toàn & Alignment",
        "Nghiên cứu làm cho AI an toàn, đúng ý người dùng: "
        "jailbreak, red-teaming, bias, guardrail.",
    ),
    "Mixture of Experts": (
        "Mixture of Experts",
        "Kiến trúc dùng nhiều sub-network chuyên biệt, mỗi token "
        "chỉ kích hoạt một phần mô hình (MoE, sparse model).",
    ),
    "3D & Robotics": (
        "3D & Robot",
        "Hiểu không gian 3D, điều khiển robot, NeRF, Gaussian Splatting, "
        "embodied AI.",
    ),
    "Audio & Speech": (
        "Âm thanh & Giọng nói",
        "Text-to-speech, nhận dạng giọng nói (ASR), xử lý âm thanh.",
    ),
    "Long Context": (
        "Ngữ cảnh dài",
        "Mô hình xử lý văn bản rất dài (hàng trăm nghìn token), "
        "mở rộng context window.",
    ),
    "Medical & Science": (
        "Y tế & Khoa học",
        "AI trong y tế, sinh học, khám phá thuốc, genomics, "
        "protein folding.",
    ),
    "Scaling & Architecture": (
        "Scaling & Kiến trúc",
        "Luật scaling, kiến trúc Transformer, SSM (Mamba), "
        "attention mechanism mới.",
    ),
    "Video Understanding": (
        "Hiểu video",
        "Phân tích video theo thời gian, nhận dạng hành động, "
        "video question answering.",
    ),
    "Benchmarks & Evaluation": (
        "Benchmark & Đánh giá",
        "Bộ dữ liệu và framework đánh giá năng lực LLM, "
        "leaderboard, test suite.",
    ),
    "Other": ("Khác", "Không thuộc các chủ đề phân loại trên."),
}


_LIFECYCLE_DISPLAY = {
    "innovation_trigger": "Innovation Trigger 🌱",
    "peak_of_inflated_expectations": "Peak of Inflated Expectations 🚀",
    "trough_of_disillusionment": "Trough of Disillusionment 📉",
    "slope_of_enlightenment": "Slope of Enlightenment 📈",
    "plateau_of_productivity": "Plateau of Productivity 🏔️",
}


def _lifecycle_label(raw: str) -> str:
    return _LIFECYCLE_DISPLAY.get(raw, raw)


def _lifecycle_desc(raw: str) -> str:
    info = _LIFECYCLE_INFO.get(raw)
    return info[1] if info else ""


def _topic_desc(t: str) -> str:
    info = _TOPIC_INFO.get(t)
    return info[1] if info else ""


# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.header("⚙️ Cấu hình truy vấn")
    query = st.text_area("Bạn muốn tìm xu hướng gì?", value="Xu hướng mới nhất về suy luận LLM")
    granularity = st.selectbox(
        "Granularity", ["daily", "weekly", "monthly"],
        format_func=lambda x: {"daily": "Theo ngày", "weekly": "Theo tuần", "monthly": "Theo tháng"}[x],
    )
    _today = date.today()
    _default_date_ref = {
        "daily":   _today.isoformat(),                          # 2026-04-16
        "weekly":  f"{_today.year}-W{_today.isocalendar()[1]:02d}",  # 2026-W16
        "monthly": _today.strftime("%Y-%m"),                    # 2026-04
    }[granularity]
    _date_help = {
        "daily":   "Định dạng: YYYY-MM-DD (ví dụ: 2026-04-16)",
        "weekly":  "Định dạng: YYYY-Www (ví dụ: 2026-W16)",
        "monthly": "Định dạng: YYYY-MM (ví dụ: 2026-04)",
    }[granularity]
    date_ref = st.text_input("Ngày tham chiếu", value=_default_date_ref, help=_date_help)
    user_id = st.text_input("User ID", value="demo_user")

    st.divider()
    st.markdown("**🤖 LLM Expert Insights**")
    use_llm = st.toggle(
        "Active LLM",
        value=True,
        help="Bật: Qwen phân tích xu hướng chuyên sâu (chậm hơn ~40s). Tắt: chỉ thống kê keyword (nhanh).",
    )
    if use_llm:
        st.caption("🟢 LLM ON — Qwen/Qwen3.5-122B sẽ đưa ra nhận định chuyên gia")
    else:
        st.caption("⚪ LLM OFF — chỉ dùng keyword statistics")

    st.divider()
    st.markdown("**🐙 GitHub Trending**")
    github_token = st.text_input(
        "GitHub Token (tùy chọn)",
        type="password",
        help="Personal Access Token để fetch GitHub trending repos. Bỏ trống nếu không dùng.",
        placeholder="github_pat_...",
    )
    if github_token:
        st.caption("🟢 GitHub ON — sẽ fetch trending repos song song với HF Papers")
    else:
        st.caption("⚪ GitHub OFF — chỉ phân tích HF Papers")

    analyze_btn = st.button("🔍 Phân tích", type="primary", use_container_width=True)

    st.divider()
    with st.expander("📖 Giải thích: Novelty Score"):
        st.markdown(
            "**Novelty score** đo mức độ **bất thường** của tổ hợp chủ đề trong bài báo.\n\n"
            "- **Dương (> 0)**: chủ đề kết hợp hiếm gặp → có thể là hướng nghiên cứu mới.\n"
            "- **Âm (< 0)**: chủ đề thường xuyên xuất hiện cùng nhau → hướng đã quen thuộc.\n\n"
            "*Dựa trên PMI (Pointwise Mutual Information) — Paper Espresso Section 4.4: "
            "bài báo có novelty cao nhận 2× upvotes trung bình.*"
        )

    with st.expander("📖 Giải thích: Lifecycle Phase"):
        for raw, (_, desc) in _LIFECYCLE_INFO.items():
            st.markdown(f"**{_LIFECYCLE_DISPLAY.get(raw, raw)}**")
            st.caption(desc)
            st.write("")

# ── Main ──────────────────────────────────────────────────────────────────────

tab_analyze, tab_search = st.tabs(["🔬 Phân tích xu hướng", "🔍 Tìm kiếm trong DB"])

with tab_search:
    st.markdown("Tìm kiếm nhanh trong **203+ papers** đã lưu — không cần chạy pipeline.")
    sc1, sc2, sc3 = st.columns([3, 1, 1])
    search_kw = sc1.text_input("Từ khoá", placeholder="security, code agent, jailbreak, watermark...", label_visibility="collapsed")
    search_sort = sc2.selectbox("Sắp xếp", ["upvotes", "novelty_score", "published_at"],
                                 format_func=lambda x: {"upvotes": "Upvotes", "novelty_score": "Novelty", "published_at": "Mới nhất"}[x],
                                 label_visibility="collapsed")
    search_limit = sc3.number_input("Số kết quả", min_value=5, max_value=100, value=20, label_visibility="collapsed")

    sf1, sf2, sf3 = st.columns(3)
    search_date_from = sf1.date_input("Từ ngày", value=None, key="sf_from")
    search_date_to = sf2.date_input("Đến ngày", value=None, key="sf_to")
    search_min_upvotes = sf3.number_input("Upvotes tối thiểu", min_value=0, value=0)

    search_btn = st.button("Tìm", type="primary")

    if search_btn and search_kw.strip():
        import httpx as _httpx
        with st.spinner("Đang tìm..."):
            try:
                _payload = {
                    "keyword": search_kw.strip(),
                    "sort_by": search_sort,
                    "limit": int(search_limit),
                    "min_upvotes": int(search_min_upvotes),
                }
                if search_date_from:
                    _payload["date_from"] = str(search_date_from)
                if search_date_to:
                    _payload["date_to"] = str(search_date_to)
                _resp = _httpx.post("http://localhost:8001/search", json=_payload, timeout=30)
                _resp.raise_for_status()
                _results = _resp.json()
            except Exception as _exc:
                st.error(f"❌ {_exc}")
                _results = []

        if _results:
            _total = _results[0].get("total_found", len(_results))
            st.caption(f"Tìm thấy **{_total}** papers · Hiển thị {len(_results)} kết quả · Sắp theo {search_sort}")
            for _p in _results:
                _lc = _p.get("lifecycle_phase") or ""
                _lc_label = _LIFECYCLE_DISPLAY.get(_lc, _lc)
                with st.expander(f"[{_p['upvotes']} ⬆] {_p['title']}", expanded=False):
                    _mc1, _mc2, _mc3, _mc4 = st.columns(4)
                    _mc1.metric("Upvotes", _p["upvotes"])
                    _mc2.metric("Novelty", f"{_p['novelty_score']:.3f}")
                    _mc3.metric("Lifecycle", _lc_label or "—")
                    _mc4.metric("Published", str(_p["published_at"]))
                    st.markdown(f"**Abstract:** {_p['abstract']}")
                    if _p.get("url"):
                        st.markdown(f"[📄 Xem paper]({_p['url']})")
        elif search_btn:
            st.info(f"Không tìm thấy paper nào với từ khoá **{search_kw}**.")

with tab_analyze:
 if analyze_btn:
    import httpx

    with st.spinner("Đang phân tích..."):
        try:
            resp = httpx.post(
                "http://localhost:8001/analyze",
                json={"query": query, "user_id": user_id,
                      "granularity": granularity, "date_ref": date_ref,
                      "use_llm": use_llm, "github_token": github_token},
                timeout=300,
            )
            resp.raise_for_status()
            report = resp.json()
        except Exception as exc:
            st.error(f"❌ Lỗi khi gọi API: {exc}")
            st.stop()

    if report.get("is_partial"):
        st.warning("⚠️ Kết quả chưa đầy đủ — agent đã đạt giới hạn bước.")

    # Cache / validation status bar
    status_cols = st.columns(4)
    status_cols[0].metric("Nguồn", "📦 Cache" if report.get("from_cache") else "🔄 Pipeline mới")
    status_cols[1].metric("Validation Score", f"{report.get('validation_score', 0):.2f}")
    status_cols[2].metric("Validation", "✅ Passed" if report.get("validation_passed") else "❌ Failed")
    if report.get("validation_notes"):
        with status_cols[3].expander("Validation notes"):
            st.caption(report["validation_notes"][:300])

    insights = report.get("insights", {})

    # ── Summary ───────────────────────────────────────────────────────────────
    st.subheader("📊 Tóm tắt")
    summary_lines = report.get("summary", "").split("\n")
    # Split tại dòng "Nhận định" để hiển thị riêng
    base_lines, insight_lines = [], []
    in_insights = False
    for line in summary_lines:
        if "Nhận định" in line:
            in_insights = True
            continue
        (insight_lines if in_insights else base_lines).append(line)

    for line in base_lines:
        if line.strip():
            st.markdown(line)

    st.divider()

    # ── Insights ──────────────────────────────────────────────────────────────
    if insights:
        st.subheader("💡 Nhận định & Xu hướng")

        llm = insights.get("llm_analysis", {})

        if llm:
            # LLM expert analysis — badge to distinguish from rule-based
            st.markdown(
                "<span style='background:#1a6b3a;color:white;padding:2px 8px;"
                "border-radius:4px;font-size:12px'>🤖 LLM Expert — Qwen3.5-122B</span>",
                unsafe_allow_html=True,
            )
            st.write("")

            if llm.get("xu_huong_chinh"):
                st.info(f"🔭 **Xu hướng chính**\n\n{llm['xu_huong_chinh']}")

            lc1, lc2 = st.columns(2)
            with lc1:
                if llm.get("diem_noi_bat"):
                    st.markdown("**📌 Điểm nổi bật**")
                    for point in llm["diem_noi_bat"]:
                        st.markdown(f"- {point}")
                if llm.get("canh_bao"):
                    st.markdown("**⚠️ Cảnh báo**")
                    for warn in llm["canh_bao"]:
                        st.markdown(f"- {warn}")
            with lc2:
                if llm.get("co_hoi_ung_dung"):
                    st.markdown("**🚀 Cơ hội ứng dụng**")
                    for opp in llm["co_hoi_ung_dung"]:
                        st.markdown(f"- {opp}")

            st.divider()
            # Statistical signals always shown as supplement
            st.markdown(
                "<span style='background:#444;color:white;padding:2px 8px;"
                "border-radius:4px;font-size:12px'>📊 Statistical Signals</span>",
                unsafe_allow_html=True,
            )
            st.write("")

        # Rule-based signals (always shown)
        signals = insights.get("signals", [])
        if signals and not llm:
            # No LLM: show as main insights
            st.markdown(
                "<span style='background:#444;color:white;padding:2px 8px;"
                "border-radius:4px;font-size:12px'>📊 Statistical Signals</span>",
                unsafe_allow_html=True,
            )
            st.write("")
        if signals:
            for s in signals:
                st.markdown(f"- {s}")

        st.write("")
        ic1, ic2 = st.columns(2)

        # Topic velocity chart
        topic_velocity = insights.get("topic_velocity", {})
        if topic_velocity:
            with ic1:
                st.markdown("**Topic Velocity** — số papers theo chủ đề")
                import pandas as pd
                df_topics = pd.DataFrame(
                    list(topic_velocity.items()), columns=["Topic", "Papers"]
                ).sort_values("Papers", ascending=True)
                st.bar_chart(df_topics.set_index("Topic"))

        # Lifecycle distribution chart
        lifecycle_dist = insights.get("lifecycle_distribution", {})
        if lifecycle_dist:
            with ic2:
                st.markdown("**Lifecycle Distribution**")
                df_lc = pd.DataFrame(
                    [(_lifecycle_label(k), v) for k, v in lifecycle_dist.items()],
                    columns=["Phase", "Count"],
                ).sort_values("Count", ascending=False)
                st.bar_chart(df_lc.set_index("Phase"))

        # Breakout & Hidden gems
        bp_col, hg_col = st.columns(2)
        breakout_papers = insights.get("breakout_papers", [])
        if breakout_papers:
            with bp_col:
                st.markdown("**🚀 Breakout Papers** — novelty cao + upvote cao")
                for p in breakout_papers:
                    st.markdown(
                        f"- [{p['upvotes']} ▲] **{p['title'][:65]}**  \n"
                        f"  novelty: `{p['novelty']:.2f}`"
                    )

        hidden_gems = insights.get("hidden_gems", [])
        if hidden_gems:
            with hg_col:
                st.markdown("**💎 Hidden Gems** — novelty cao, chưa được chú ý")
                for p in hidden_gems:
                    st.markdown(
                        f"- [{p['upvotes']} ▲] **{p['title'][:65]}**  \n"
                        f"  novelty: `{p['novelty']:.2f}`"
                    )

        # Topic co-occurrence
        cooc = insights.get("topic_cooccurrence", [])
        if cooc:
            st.markdown("**🔗 Topic Co-occurrence** — các cặp chủ đề xuất hiện cùng nhau")
            cooc_cols = st.columns(min(len(cooc), 3))
            for i, pair in enumerate(cooc[:3]):
                with cooc_cols[i]:
                    st.metric(
                        f"{pair['topics'][0]} + {pair['topics'][1]}",
                        f"{pair['count']} papers",
                    )

        # ── GitHub Insights ───────────────────────────────────────────────────
        gh = insights.get("github", {})
        if gh and gh.get("total", 0) > 0:
            st.divider()
            st.markdown("### 🐙 Phân tích GitHub Trending Repos")
            st.caption(f"{gh['total']} repos · star median: {gh['star_median']} · velocity median: {gh['velocity_median']:.1f} stars/day")

            gi1, gi2 = st.columns(2)

            # Top repo & velocity repo
            with gi1:
                if gh.get("top_repo"):
                    tr = gh["top_repo"]
                    st.markdown("**🏆 Repo nhiều stars nhất**")
                    url = tr.get("url", "")
                    title = tr["title"]
                    st.markdown(f"[{title}]({url})" if url else title)
                    st.metric("Stars", tr["stars"])

                if gh.get("top_velocity_repo"):
                    vr = gh["top_velocity_repo"]
                    st.markdown("**⚡ Repo tăng nhanh nhất**")
                    url = vr.get("url", "")
                    title = vr["title"]
                    st.markdown(f"[{title}]({url})" if url else title)
                    st.metric("Stars/day", f"{vr['velocity']:.1f}")

            with gi2:
                lang_dist = gh.get("language_distribution", {})
                if lang_dist:
                    st.markdown("**💻 Ngôn ngữ phổ biến**")
                    import pandas as pd
                    df_lang = pd.DataFrame(
                        list(lang_dist.items()), columns=["Language", "Repos"]
                    ).sort_values("Repos", ascending=True)
                    st.bar_chart(df_lang.set_index("Language"))

            # GitHub topic velocity chart
            gh_topics = gh.get("topic_velocity", {})
            if gh_topics:
                st.markdown("**GitHub Topic Velocity**")
                import pandas as pd
                df_gh = pd.DataFrame(
                    list(gh_topics.items()), columns=["Topic", "Repos"]
                ).sort_values("Repos", ascending=True)
                st.bar_chart(df_gh.set_index("Topic"))

            # Top 5 repos by stars
            top_by_stars = gh.get("top_repos_by_stars", [])
            if top_by_stars:
                st.markdown("**🏅 Top 5 Repos nhiều Stars nhất**")
                for i, r in enumerate(top_by_stars, 1):
                    url = r.get("url", "")
                    lang = f" · `{r['language']}`" if r.get("language") else ""
                    topics_str = " · ".join(f"`{t}`" for t in r.get("topics", [])[:3])
                    velocity_str = f" · {r['velocity']:.1f} ⭐/day" if r.get("velocity", 0) > 0 else ""
                    title_link = f"[**{r['title']}**]({url})" if url else f"**{r['title']}**"
                    insight = r.get("insight", "").strip() or r.get("description", "").strip()
                    st.markdown(
                        f"{i}. ⭐ **{r['stars']:,}**{velocity_str}{lang}  {title_link}"
                        + (f"  \n   {topics_str}" if topics_str else "")
                    )
                    if insight:
                        st.caption(insight)

            # Breakout repos
            breakout_repos = gh.get("breakout_repos", [])
            if breakout_repos:
                st.markdown("**🚀 Breakout Repos** — tăng sao nhanh nhất")
                for r in breakout_repos:
                    url = r.get("url", "")
                    lang = f" · `{r['language']}`" if r.get("language") else ""
                    topics_str = " · ".join(f"`{t}`" for t in r.get("topics", [])[:3])
                    st.markdown(
                        f"- ⭐ {r['stars']} ({r['velocity']:.1f}/day){lang}  "
                        f"[**{r['title']}**]({url})" + (f"  \n  {topics_str}" if topics_str else "")
                    )

            # Cross-signal
            cross = insights.get("cross_topics", [])
            if cross:
                st.markdown("**🔀 Cross-signal HF × GitHub** — topics xuất hiện ở cả hai nguồn")
                st.success("Topics sau đang được quan tâm đồng thời trong cả research papers lẫn open-source repos — tín hiệu xu hướng mạnh:")
                st.write(" · ".join(f"`{t}`" for t in cross))

            # GitHub-exclusive practitioner trends
            gh_exclusive = insights.get("github_exclusive_trends", [])
            if gh_exclusive:
                st.markdown("**📡 Xu hướng thực chiến GitHub-only** — không xuất hiện trong HF papers")
                st.info("Những từ khoá này được cộng đồng dev dùng trực tiếp — thường đi trước academic papers vài tháng:")
                tags_str = "  ".join(
                    f"`{t['tag']}` ×{t['count']}" for t in gh_exclusive
                )
                st.markdown(tags_str)

        # ── Synthesis ─────────────────────────────────────────────────────────
        synthesis = insights.get("synthesis", {})
        if synthesis:
            st.divider()
            st.subheader("🔮 Tổng hợp Cross-source")
            st.markdown(
                "<span style='background:#1a3d6b;color:white;padding:2px 8px;"
                "border-radius:4px;font-size:12px'>🤖 LLM Synthesis — HF Papers × GitHub</span>"
                if use_llm else
                "<span style='background:#444;color:white;padding:2px 8px;"
                "border-radius:4px;font-size:12px'>📊 Rule-based Synthesis</span>",
                unsafe_allow_html=True,
            )
            st.write("")

            if synthesis.get("ket_luan_chung"):
                st.info(f"🌐 **Bức tranh toàn cảnh**\n\n{synthesis['ket_luan_chung']}")

            syn_c1, syn_c2 = st.columns(2)

            with syn_c1:
                if synthesis.get("lien_ket_manh"):
                    st.markdown("**🔗 Liên kết mạnh** *(xuất hiện ở cả Research + GitHub)*")
                    for item in synthesis["lien_ket_manh"]:
                        st.markdown(f"- {item}")

                if synthesis.get("phan_ky"):
                    st.markdown("**↔️ Phân kỳ** *(Research ≠ Practice)*")
                    for item in synthesis["phan_ky"]:
                        st.markdown(f"- {item}")

            with syn_c2:
                if synthesis.get("co_hoi_noi_bat"):
                    st.markdown("**🚀 Cơ hội nổi bật**")
                    for item in synthesis["co_hoi_noi_bat"]:
                        st.markdown(f"- {item}")

                if synthesis.get("du_bao"):
                    st.markdown("**📈 Dự báo ngắn hạn**")
                    for item in synthesis["du_bao"]:
                        st.markdown(f"- {item}")

    st.divider()

    # ── Topics & Keywords ────────────────────────────────────────────────────
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("🔥 Chủ đề nổi bật")
        for t in report.get("top_topics", []):
            count = (insights.get("topic_velocity") or {}).get(t, "")
            suffix = f" ({count} papers)" if count else ""
            st.markdown(f"**{t}**{suffix}", help=_topic_desc(t))
    with col2:
        st.subheader("🏷️ Từ khoá kỹ thuật")
        for k in report.get("trending_keywords", []):
            count = (insights.get("keyword_velocity") or {}).get(k, "")
            suffix = f" ({count})" if count else ""
            st.markdown(f"- `{k}`{suffix}")

    st.divider()

    # ── GitHub Repos ──────────────────────────────────────────────────────────
    all_items = report.get("papers", [])
    github_repos = [p for p in all_items if p.get("source") == "github"]
    hf_papers = [p for p in all_items if p.get("source", "hf") != "github"]

    if github_repos:
        st.subheader(f"🐙 GitHub Trending Repos ({len(github_repos)} repos)")
        st.caption("Repos AI/ML nổi bật trên GitHub trong cùng khoảng thời gian.")

        for repo in sorted(github_repos, key=lambda r: r.get("upvotes", 0), reverse=True):
            stars = repo.get("upvotes", 0)
            velocity = repo.get("star_velocity", 0.0)
            lang = repo.get("language", "")
            url = repo.get("url", "")
            topics = repo.get("topics", [])
            keywords = repo.get("keywords", [])
            title = repo.get("title", repo.get("paper_id", ""))
            desc = repo.get("abstract", "")

            velocity_str = f" · ⚡ {velocity:.1f} stars/day" if velocity else ""
            lang_str = f" · `{lang}`" if lang else ""
            label = f"⭐ {stars}{velocity_str}{lang_str}  **{title}**"

            with st.expander(label):
                rc1, rc2, rc3 = st.columns(3)
                rc1.metric("Stars", stars)
                rc2.metric("Stars/day", f"{velocity:.1f}")
                rc3.metric("Language", lang or "—")

                if topics:
                    st.markdown(f"**Topics:** {' · '.join(f'`{t}`' for t in topics[:6])}")
                if keywords:
                    st.markdown(f"**Keywords:** {' · '.join(f'`{k}`' for k in keywords)}")
                if desc:
                    st.write(desc[:300])
                if url:
                    st.markdown(f"[🔗 Mở trên GitHub]({url})")

        st.divider()

    # ── Papers ────────────────────────────────────────────────────────────────
    papers = hf_papers
    st.subheader(f"📄 Bài báo HF ({len(papers)} bài, sắp xếp theo upvote)")

    breakout_ids = {p["paper_id"] for p in insights.get("breakout_papers", [])}
    gem_ids = {p["paper_id"] for p in insights.get("hidden_gems", [])}

    for paper in sorted(papers, key=lambda p: p.get("upvotes", 0), reverse=True):
        lifecycle_raw = paper.get("lifecycle_phase", "")
        lifecycle_label = _lifecycle_label(lifecycle_raw)
        lifecycle_desc_text = _lifecycle_desc(lifecycle_raw)
        topics = paper.get("topics", [])
        pid = paper.get("paper_id", "")

        badge = ""
        if pid in breakout_ids:
            badge = " 🚀"
        elif pid in gem_ids:
            badge = " 💎"

        with st.expander(f"[{paper.get('upvotes', 0)} ▲]{badge}  {paper['title']}"):
            col_a, col_b, col_c = st.columns(3)
            col_a.metric("Upvotes", paper.get("upvotes", 0))
            col_b.metric(
                "Novelty",
                f"{paper.get('novelty_score', 0):.2f}",
                help="Dương = tổ hợp chủ đề bất thường (mới). Âm = tổ hợp phổ biến.",
            )
            col_c.metric("Lifecycle", lifecycle_label, help=lifecycle_desc_text)

            if topics:
                st.markdown("**Topics:**")
                topic_cols = st.columns(len(topics))
                for i, t in enumerate(topics):
                    topic_cols[i].markdown(f"**{t}**", help=_topic_desc(t))

            keywords = paper.get("keywords", [])
            if keywords:
                st.markdown(f"**Keywords:** {' · '.join(f'`{k}`' for k in keywords)}")

            authors = paper.get("authors", [])
            if authors:
                st.caption(f"Authors: {', '.join(authors[:5])}{'...' if len(authors) > 5 else ''}")

            abstract = paper.get("abstract", "")
            st.markdown("**Abstract:**")
            st.write(abstract[:500] + ("..." if len(abstract) > 500 else ""))

    st.divider()
    m1, m2, m3 = st.columns(3)
    m1.metric("Số bước agent", report.get("agent_steps_used", 0))
    m2.metric("Tổng bài phân tích", len(papers))
    m3.metric("Kết quả đầy đủ", "Có" if not report.get("is_partial") else "Không")

    with st.expander("🗂️ Raw JSON"):
        st.json(report)
