"""Local AI Coding Assistant - Streamlit UI.  Owner: Hisham Zakaria"""
import streamlit as st

from core import config
from core.code_tools import extract_code, make_diff, trim_messages
from core.metrics import function_report, line_counts
from core.ollama_client import OllamaClient, OllamaError
from core.project_scanner import ScanError, build_report, scan_zip
from core.prompts import (LANGUAGE_REPLY, REWRITE_TASKS, SYSTEM_PROMPT, TASKS,
                          build_prompt)
from core.static_checker import check_python, format_issues

st.set_page_config(page_title="Local AI Coding Assistant", page_icon="💻", layout="wide")


def ask(client, model, messages, temperature):
    """Stream one reply. Returns the text, or None if it failed."""
    box, answer = st.empty(), ""
    try:
        with st.spinner("Thinking locally..."):
            for piece in client.chat(model, trim_messages(messages, config.MAX_CHAT_CHARS),
                                     temperature):
                answer += piece
                box.markdown(answer + "▌")
    except OllamaError as exc:
        box.markdown(answer)
        st.error(str(exc))
        return None
    box.markdown(answer)
    if not answer.strip():
        st.error("The model returned an empty answer. Please try again.")
        return None
    return answer


def transcript(session):
    parts = [f"# {session['task']} ({session['language']})"]
    for message in session["messages"][2:]:
        title = "Assistant" if message["role"] == "assistant" else "You"
        parts.append(f"## {title}\n\n{message['content']}")
    return "\n\n".join(parts) + "\n"


def show_rewrite(session):
    """Diff and checks for the latest rewritten file."""
    answer = session["messages"][2]["content"]
    new_code = extract_code(answer)
    if new_code is None:
        st.info("No complete code block found, so there is no diff to show.")
        return
    st.subheader("Changes in the first suggestion")
    diff = make_diff(session["code"], new_code)
    if diff:
        st.code(diff, language="diff")
    else:
        st.info("The suggested code is the same as the original.")
    if session["language"] == "Python":
        problems = [i for i in check_python(new_code) if i.message.startswith(("Syntax", "Code could"))]
        if problems:
            st.error("The suggested code does not compile:\n\n" + format_issues(problems))
        else:
            st.success("Syntax check passed. This does not prove the logic is correct.")
    st.warning("Check that no code is missing before you replace your file.")
    extension = config.LANGUAGES[session["language"]][0]
    st.download_button("Download suggested code", new_code,
                       file_name=f"suggested.{extension}")


def assistant_tab(client, model, temperature, reply_in):
    language = st.selectbox("Programming language", list(config.LANGUAGES))
    source = st.radio("Input", ["Paste code", "Upload file"], horizontal=True)
    code = ""
    if source == "Paste code":
        code = st.text_area("Your code", height=300, placeholder="Paste your code here...")
    else:
        uploaded = st.file_uploader("Upload a source file", type=config.LANGUAGES[language])
        if uploaded:
            try:
                code = uploaded.getvalue().decode("utf-8-sig")
                st.code(code, language=None)
            except UnicodeDecodeError:
                st.error("Please upload a UTF-8 text file.")

    task = st.selectbox("Task", list(TASKS))
    target = ""
    if task == "Convert Language":
        target = st.selectbox("Convert to", [x for x in config.LANGUAGES
                                             if x not in (language, "Other")])
    run = st.button("Run", type="primary")

    if run:
        st.session_state.current = None
        if not code.strip():
            st.warning("Please add some code first.")
        elif len(code) > config.MAX_CODE_CHARS:
            st.warning(f"Code is too long ({len(code)} characters, limit "
                       f"{config.MAX_CODE_CHARS}). Send it in smaller parts.")
        else:
            issues = []
            if language == "Python" and task in ("Detect Errors", "Fix Code",
                                                 "Suggest Improvements"):
                issues = check_python(code)
                st.subheader("Quick static check")
                if issues:
                    st.markdown(format_issues(issues))
                else:
                    st.info("The basic rules found nothing. This does not prove the code is bug-free.")
            if not model:
                st.error("AI analysis needs Ollama running with a model installed.")
            else:
                prompt = build_prompt(task, language, code, reply_in,
                                      format_issues(issues), target)
                messages = [{"role": "system", "content": SYSTEM_PROMPT},
                            {"role": "user", "content": prompt}]
                st.subheader(f"AI result: {task}")
                answer = ask(client, model, messages, temperature)
                if answer:
                    messages.append({"role": "assistant", "content": answer})
                    session = {"task": task, "language": language, "code": code,
                               "messages": messages}
                    st.session_state.current = session
                    st.session_state.history.insert(0, session)
                    del st.session_state.history[10:]

    session = st.session_state.current
    if not session:
        return
    if not run:   # on later reruns, redraw the saved conversation
        st.subheader(f"AI result: {session['task']} ({session['language']})")
        st.caption("This result is for the code you last ran.")
        for message in session["messages"][2:]:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
    if session["task"] in REWRITE_TASKS:
        show_rewrite(session)
    st.caption("AI answers can be wrong. Verify suggestions before using them.")

    with st.form("follow_up", clear_on_submit=True):
        question = st.text_input("Ask a follow-up question about this code")
        sent = st.form_submit_button("Ask")
    if sent and question.strip():
        if not model:
            st.error("Ollama is not available.")
        elif len(question) > 2000:
            st.warning("Please keep the question under 2,000 characters.")
        else:
            messages = session["messages"] + [{"role": "user", "content": question}]
            answer = ask(client, model, messages, temperature)
            if answer:
                session["messages"] = messages + [{"role": "assistant", "content": answer}]
                st.rerun()
    st.download_button("Download conversation (.md)", transcript(session),
                       file_name="conversation.md")


def metrics_tab():
    st.write("Measure Python code. No model needed, and the code is never run.")
    code = st.text_area("Python code", height=300, key="metrics_code")
    if not code.strip():
        return
    for column, (name, value) in zip(st.columns(3), line_counts(code).items()):
        column.metric(f"{name} lines", value)
    issues = check_python(code)
    if issues:
        st.markdown(format_issues(issues))
    rows = function_report(code)
    if rows:
        st.dataframe(rows, use_container_width=True, hide_index=True)
        st.caption("Complexity is approximate. Above 10 is a good sign to split a function.")
    else:
        st.info("No functions to measure (or the code has a syntax error).")


def project_tab():
    st.write("Upload a ZIP of a Python project (up to 5 MB) for a quick rule-based scan.")
    uploaded = st.file_uploader("Project ZIP", type=["zip"])
    if not uploaded:
        return
    try:
        results, skipped = scan_zip(uploaded.getvalue())
    except ScanError as exc:
        st.error(str(exc))
        return
    if not results:
        st.warning("No readable Python files were scanned.")
    if skipped:
        st.warning(f"{len(skipped)} file(s) were skipped. The report lists them.")
    report = build_report(results, skipped)
    st.download_button("Download report (.md)", report, file_name="scan_report.md")
    st.markdown(report)


def open_session(item):
    st.session_state.current = item


def clear_history():
    st.session_state.history = []
    st.session_state.current = None


def show_history():
    st.subheader("History")
    history = st.session_state.history
    for number, item in enumerate(history):
        st.button(f"{len(history) - number}. {item['task']}", key=f"history_{number}",
                  on_click=open_session, args=(item,))
    st.button("Clear history", on_click=clear_history)


def main():
    st.title("💻 Local AI Coding Assistant")
    st.caption("Explain, debug, fix, test and document code with a local LLM.")
    st.session_state.setdefault("history", [])
    st.session_state.setdefault("current", None)
    client = OllamaClient()

    with st.sidebar:
        st.header("Settings")
        model = None
        try:
            models = client.list_models()
            if models:
                index = models.index(config.DEFAULT_MODEL) if config.DEFAULT_MODEL in models else 0
                model = st.selectbox("Model", models, index=index)
                st.success("Ollama connected")
            else:
                st.warning(f"No models found. Run: `ollama pull {config.DEFAULT_MODEL}`")
        except OllamaError as exc:
            st.error(str(exc))
        temperature = st.slider("Creativity (temperature)", 0.0, 1.0, 0.2, 0.1)
        reply_in = st.radio("Answer language", list(LANGUAGE_REPLY))
        st.markdown("---")
        st.caption("Owner: **Hisham Zakaria**")

    tab_ai, tab_metrics, tab_project = st.tabs(["🤖 Assistant", "📊 Code Metrics", "📁 Project Scan"])
    with tab_ai:
        assistant_tab(client, model, temperature, reply_in)
    with tab_metrics:
        metrics_tab()
    with tab_project:
        project_tab()
    # Drawn last so a result created in this run is listed immediately.
    with st.sidebar:
        show_history()


main()
