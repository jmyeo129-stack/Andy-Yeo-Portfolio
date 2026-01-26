import json
import os
import re
import tkinter as tk
from dataclasses import dataclass, field
from tkinter import filedialog, messagebox, ttk
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


CONFIG_PATH = "config.json"

LANGUAGE_LABELS = ["한국어", "영어", "중국어(간체)"]
LANGUAGE_MAP = {
    "한국어": "KO",
    "영어": "EN",
    "중국어(간체)": "ZH"
}

SOURCE_TERM_KEYS = {
    "term",
    "korean",
    "korterm",
    "termnm",
    "lawterm",
    "law_term",
    "termkor",
    "term_kr"
}

TARGET_TERM_KEYS = {
    "eng",
    "english",
    "engterm",
    "termeng",
    "term_en",
    "term_en_us"
}


@dataclass
class AppConfig:
    law_api_url: str = ""
    law_api_key: str = ""
    law_api_key_param: str = "serviceKey"
    law_api_extra_params: str = ""
    deepl_api_url: str = "https://api-free.deepl.com/v2/translate"
    deepl_api_key: str = ""

    @classmethod
    def load(cls) -> "AppConfig":
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as file:
                data = json.load(file)
            return cls(**data)
        return cls(
            law_api_url=os.environ.get("LAW_API_URL", ""),
            law_api_key=os.environ.get("LAW_API_KEY", ""),
            law_api_key_param=os.environ.get("LAW_API_KEY_PARAM", "serviceKey"),
            law_api_extra_params=os.environ.get("LAW_API_EXTRA_PARAMS", ""),
            deepl_api_url=os.environ.get(
                "DEEPL_API_URL", "https://api-free.deepl.com/v2/translate"
            ),
            deepl_api_key=os.environ.get("DEEPL_API_KEY", "")
        )

    def save(self) -> None:
        with open(CONFIG_PATH, "w", encoding="utf-8") as file:
            json.dump(self.__dict__, file, ensure_ascii=False, indent=2)


@dataclass
class TermEntry:
    source: str
    target: str


@dataclass
class TermStore:
    entries: list[TermEntry] = field(default_factory=list)

    def add(self, source: str, target: str) -> None:
        source = source.strip()
        target = target.strip()
        if not source or not target:
            return
        if any(entry.source == source and entry.target == target for entry in self.entries):
            return
        self.entries.append(TermEntry(source=source, target=target))

    def remove(self, index: int) -> None:
        if 0 <= index < len(self.entries):
            self.entries.pop(index)

    def as_pairs(self) -> list[tuple[str, str]]:
        return [(entry.source, entry.target) for entry in self.entries]


class LawTranslationApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("법령용어 번역 도우미")
        self.root.geometry("1100x720")

        self.config = AppConfig.load()
        self.term_store = TermStore()

        self.container = ttk.Frame(root, padding=16)
        self.container.pack(fill=tk.BOTH, expand=True)

        self.main_frame = MainFrame(self)
        self.text_frame = TextTranslateFrame(self)
        self.file_frame = FileTranslateFrame(self)

        self.show_main()

    def show_main(self) -> None:
        self._show_frame(self.main_frame)

    def show_text(self) -> None:
        self._show_frame(self.text_frame)

    def show_file(self) -> None:
        self._show_frame(self.file_frame)

    def _show_frame(self, frame: ttk.Frame) -> None:
        for child in self.container.winfo_children():
            child.pack_forget()
        frame.refresh()
        frame.pack(fill=tk.BOTH, expand=True)


class MainFrame(ttk.Frame):
    def __init__(self, app: LawTranslationApp) -> None:
        super().__init__(app.container)
        self.app = app

        title = ttk.Label(self, text="법령용어 번역 도우미", font=("Arial", 20, "bold"))
        title.pack(anchor="w", pady=(0, 12))

        self.config_section = ttk.LabelFrame(self, text="API 설정", padding=12)
        self.config_section.pack(fill=tk.X, pady=(0, 16))

        self.entries: dict[str, tk.Entry] = {}
        self._add_entry("법령용어 API URL", "law_api_url")
        self._add_entry("법령용어 API 키", "law_api_key")
        self._add_entry("법령용어 API 키 파라미터", "law_api_key_param")
        self._add_entry("법령용어 API 추가 파라미터", "law_api_extra_params")
        self._add_entry("DeepL API URL", "deepl_api_url")
        self._add_entry("DeepL API 키", "deepl_api_key")

        save_button = ttk.Button(self, text="설정 저장", command=self.save_config)
        save_button.pack(anchor="e")

        nav = ttk.Frame(self)
        nav.pack(fill=tk.X, pady=(24, 0))

        text_button = ttk.Button(nav, text="텍스트 번역", command=self.app.show_text)
        file_button = ttk.Button(nav, text="파일 번역", command=self.app.show_file)
        text_button.pack(side=tk.LEFT, padx=(0, 12))
        file_button.pack(side=tk.LEFT)

    def _add_entry(self, label: str, key: str) -> None:
        row = ttk.Frame(self.config_section)
        row.pack(fill=tk.X, pady=4)
        ttk.Label(row, text=label, width=26).pack(side=tk.LEFT)
        entry = ttk.Entry(row)
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.entries[key] = entry

    def refresh(self) -> None:
        for key, entry in self.entries.items():
            value = getattr(self.app.config, key)
            entry.delete(0, tk.END)
            entry.insert(0, value)

    def save_config(self) -> None:
        for key, entry in self.entries.items():
            setattr(self.app.config, key, entry.get().strip())
        self.app.config.save()
        messagebox.showinfo("저장 완료", "설정이 저장되었습니다.")


class TermPanel(ttk.LabelFrame):
    def __init__(self, parent: ttk.Frame, app: LawTranslationApp) -> None:
        super().__init__(parent, text="법령용어", padding=12)
        self.app = app
        self.query_entry = ttk.Entry(self)
        self.query_entry.pack(fill=tk.X)

        fetch_button = ttk.Button(self, text="용어 불러오기", command=self.fetch_terms)
        fetch_button.pack(anchor="w", pady=(8, 8))

        list_frame = ttk.Frame(self)
        list_frame.pack(fill=tk.BOTH, expand=True)

        self.term_list = tk.Listbox(list_frame, height=8)
        self.term_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.term_list.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.term_list.config(yscrollcommand=scrollbar.set)

        form = ttk.Frame(self)
        form.pack(fill=tk.X, pady=(8, 0))

        self.source_entry = ttk.Entry(form)
        self.target_entry = ttk.Entry(form)
        self.source_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))
        self.target_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 6))

        add_button = ttk.Button(form, text="용어 추가", command=self.add_term)
        remove_button = ttk.Button(form, text="선택 삭제", command=self.remove_term)
        add_button.pack(side=tk.LEFT, padx=(0, 6))
        remove_button.pack(side=tk.LEFT)

        self.status = ttk.Label(self, text="")
        self.status.pack(anchor="w", pady=(6, 0))

    def refresh(self) -> None:
        self.term_list.delete(0, tk.END)
        for source, target in self.app.term_store.as_pairs():
            self.term_list.insert(tk.END, f"{source} → {target}")

    def add_term(self) -> None:
        source = self.source_entry.get().strip()
        target = self.target_entry.get().strip()
        if not source or not target:
            self.status.config(text="원문/번역 용어를 입력하세요.")
            return
        self.app.term_store.add(source, target)
        self.source_entry.delete(0, tk.END)
        self.target_entry.delete(0, tk.END)
        self.refresh()

    def remove_term(self) -> None:
        selection = self.term_list.curselection()
        if not selection:
            return
        self.app.term_store.remove(selection[0])
        self.refresh()

    def fetch_terms(self) -> None:
        query = self.query_entry.get().strip()
        if not query:
            self.status.config(text="검색어를 입력하세요.")
            return
        try:
            data = fetch_law_terms(query, self.app.config)
        except (HTTPError, URLError, ValueError) as error:
            self.status.config(text=f"용어 불러오기 실패: {error}")
            return

        pairs = extract_term_pairs(data)
        if not pairs:
            self.status.config(text="용어를 찾지 못했습니다. 수동으로 추가하세요.")
            return
        for source, target in pairs:
            self.app.term_store.add(source, target)
        self.refresh()
        self.status.config(text=f"{len(pairs)}개 용어를 추가했습니다.")


class TextTranslateFrame(ttk.Frame):
    def __init__(self, app: LawTranslationApp) -> None:
        super().__init__(app.container)
        self.app = app

        header = ttk.Frame(self)
        header.pack(fill=tk.X)
        ttk.Button(header, text="← 메인", command=self.app.show_main).pack(side=tk.LEFT)
        ttk.Label(header, text="텍스트 번역", font=("Arial", 16, "bold")).pack(
            side=tk.LEFT, padx=(12, 0)
        )

        content = ttk.Frame(self)
        content.pack(fill=tk.BOTH, expand=True, pady=(16, 0))

        left = ttk.Frame(content)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.term_panel = TermPanel(left, app)
        self.term_panel.pack(fill=tk.X, pady=(0, 12))

        ttk.Label(left, text="원문 텍스트").pack(anchor="w")
        self.source_text = tk.Text(left, height=10)
        self.source_text.pack(fill=tk.BOTH, expand=True)

        settings = ttk.Frame(left)
        settings.pack(fill=tk.X, pady=(12, 0))

        ttk.Label(settings, text="원문 언어(선택)").grid(row=0, column=0, sticky="w")
        ttk.Label(settings, text="번역 언어").grid(row=0, column=1, sticky="w", padx=(12, 0))

        self.source_lang = ttk.Combobox(settings, values=LANGUAGE_LABELS, state="readonly")
        self.target_lang = ttk.Combobox(settings, values=LANGUAGE_LABELS, state="readonly")
        self.source_lang.grid(row=1, column=0, sticky="ew")
        self.target_lang.grid(row=1, column=1, sticky="ew", padx=(12, 0))
        settings.columnconfigure(0, weight=1)
        settings.columnconfigure(1, weight=1)

        self.translate_button = ttk.Button(
            left, text="DeepL 번역 실행", command=self.translate_text
        )
        self.translate_button.pack(anchor="w", pady=(12, 0))

        right = ttk.Frame(content)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(16, 0))

        ttk.Label(right, text="번역 결과").pack(anchor="w")
        self.result_text = tk.Text(right, height=10)
        self.result_text.pack(fill=tk.BOTH, expand=True)

        self.status = ttk.Label(self, text="")
        self.status.pack(anchor="w", pady=(8, 0))

    def refresh(self) -> None:
        self.term_panel.refresh()
        self.source_lang.set("한국어")
        self.target_lang.set("영어")

    def translate_text(self) -> None:
        text = self.source_text.get("1.0", tk.END).strip()
        if not text:
            self.status.config(text="번역할 텍스트를 입력하세요.")
            return
        source_label = self.source_lang.get().strip()
        target_label = self.target_lang.get().strip()
        if not source_label or not target_label:
            self.status.config(text="언어를 선택하세요.")
            return
        if source_label == target_label:
            self.status.config(
                text="원문 언어와 번역 언어가 동일합니다. 번역 작업을 실행할 수 없습니다."
            )
            return
        source_code = LANGUAGE_MAP.get(source_label)
        target_code = LANGUAGE_MAP.get(target_label)

        try:
            translated = translate_with_deepl(
                text,
                self.app.config,
                source_lang=source_code,
                target_lang=target_code
            )
        except (HTTPError, URLError, ValueError) as error:
            self.status.config(text=f"번역 실패: {error}")
            return

        translated = apply_term_replacements(translated, self.app.term_store.as_pairs())
        self.result_text.delete("1.0", tk.END)
        self.result_text.insert(tk.END, translated)
        highlight_terms(self.source_text, self.app.term_store.as_pairs(), "source")
        highlight_terms(self.result_text, self.app.term_store.as_pairs(), "target")
        self.status.config(text="번역 완료")


class FileTranslateFrame(ttk.Frame):
    def __init__(self, app: LawTranslationApp) -> None:
        super().__init__(app.container)
        self.app = app
        self.file_path: str | None = None

        header = ttk.Frame(self)
        header.pack(fill=tk.X)
        ttk.Button(header, text="← 메인", command=self.app.show_main).pack(side=tk.LEFT)
        ttk.Label(header, text="파일 번역", font=("Arial", 16, "bold")).pack(
            side=tk.LEFT, padx=(12, 0)
        )

        content = ttk.Frame(self)
        content.pack(fill=tk.BOTH, expand=True, pady=(16, 0))

        left = ttk.Frame(content)
        left.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.term_panel = TermPanel(left, app)
        self.term_panel.pack(fill=tk.X, pady=(0, 12))

        file_row = ttk.Frame(left)
        file_row.pack(fill=tk.X)
        ttk.Label(file_row, text="파일 선택").pack(side=tk.LEFT)
        ttk.Button(file_row, text="찾기", command=self.select_file).pack(side=tk.LEFT, padx=8)
        self.file_label = ttk.Label(file_row, text="선택된 파일 없음")
        self.file_label.pack(side=tk.LEFT)

        lang_row = ttk.Frame(left)
        lang_row.pack(fill=tk.X, pady=(12, 0))

        ttk.Label(lang_row, text="원문 언어(선택)").grid(row=0, column=0, sticky="w")
        ttk.Label(lang_row, text="번역 언어").grid(row=0, column=1, sticky="w", padx=(12, 0))
        self.source_lang = ttk.Combobox(lang_row, values=LANGUAGE_LABELS, state="readonly")
        self.target_lang = ttk.Combobox(lang_row, values=LANGUAGE_LABELS, state="readonly")
        self.source_lang.grid(row=1, column=0, sticky="ew")
        self.target_lang.grid(row=1, column=1, sticky="ew", padx=(12, 0))
        lang_row.columnconfigure(0, weight=1)
        lang_row.columnconfigure(1, weight=1)

        ttk.Button(left, text="파일 번역 실행", command=self.translate_file).pack(
            anchor="w", pady=(12, 0)
        )

        right = ttk.Frame(content)
        right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(16, 0))
        ttk.Label(right, text="번역 결과").pack(anchor="w")
        self.result_text = tk.Text(right, height=20)
        self.result_text.pack(fill=tk.BOTH, expand=True)

        self.status = ttk.Label(self, text="")
        self.status.pack(anchor="w", pady=(8, 0))

    def refresh(self) -> None:
        self.term_panel.refresh()
        self.source_lang.set("한국어")
        self.target_lang.set("영어")

    def select_file(self) -> None:
        path = filedialog.askopenfilename(
            title="번역할 파일 선택",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        if path:
            self.file_path = path
            self.file_label.config(text=os.path.basename(path))

    def translate_file(self) -> None:
        if not self.file_path:
            self.status.config(text="파일을 선택하세요.")
            return
        source_label = self.source_lang.get().strip()
        target_label = self.target_lang.get().strip()
        if not source_label or not target_label:
            self.status.config(text="언어를 선택하세요.")
            return
        if source_label == target_label:
            self.status.config(
                text="원문 언어와 번역 언어가 동일합니다. 번역 작업을 실행할 수 없습니다."
            )
            return
        source_code = LANGUAGE_MAP.get(source_label)
        target_code = LANGUAGE_MAP.get(target_label)

        try:
            with open(self.file_path, "r", encoding="utf-8") as file:
                content = file.read()
        except OSError as error:
            self.status.config(text=f"파일 읽기 실패: {error}")
            return

        try:
            translated = translate_with_deepl(
                content,
                self.app.config,
                source_lang=source_code,
                target_lang=target_code
            )
        except (HTTPError, URLError, ValueError) as error:
            self.status.config(text=f"번역 실패: {error}")
            return

        translated = apply_term_replacements(translated, self.app.term_store.as_pairs())
        output_path = build_output_path(self.file_path)
        try:
            with open(output_path, "w", encoding="utf-8") as file:
                file.write(translated)
        except OSError as error:
            self.status.config(text=f"파일 저장 실패: {error}")
            return

        self.result_text.delete("1.0", tk.END)
        self.result_text.insert(tk.END, translated)
        highlight_terms(self.result_text, self.app.term_store.as_pairs(), "target")
        self.status.config(text=f"번역 완료: {output_path}")


def fetch_law_terms(query: str, config: AppConfig) -> dict:
    if not config.law_api_url:
        raise ValueError("법령용어 API URL이 설정되지 않았습니다.")

    if "{query}" in config.law_api_url:
        url = config.law_api_url.replace("{query}", query)
        if "{apiKey}" in url:
            url = url.replace("{apiKey}", config.law_api_key)
    else:
        params = {"query": query}
        if config.law_api_key:
            params[config.law_api_key_param] = config.law_api_key
        if config.law_api_extra_params:
            for pair in config.law_api_extra_params.split("&"):
                if not pair:
                    continue
                key, _, value = pair.partition("=")
                params[key] = value
        url = f"{config.law_api_url}?{urlencode(params, doseq=True)}"

    request = Request(url, headers={"Accept": "application/json"})
    with urlopen(request, timeout=20) as response:
        payload = response.read().decode("utf-8")
    return json.loads(payload)


def translate_with_deepl(
    text: str,
    config: AppConfig,
    source_lang: str | None,
    target_lang: str
) -> str:
    if not config.deepl_api_key:
        raise ValueError("DeepL API 키가 설정되지 않았습니다.")

    segments = split_sentences(text)
    params = [("text", segment) for segment in segments if segment.strip() != ""]
    params.append(("target_lang", target_lang))
    if source_lang:
        params.append(("source_lang", source_lang))

    data = urlencode(params, doseq=True).encode("utf-8")
    request = Request(
        config.deepl_api_url,
        data=data,
        headers={
            "Authorization": f"DeepL-Auth-Key {config.deepl_api_key}",
            "Content-Type": "application/x-www-form-urlencoded"
        }
    )

    with urlopen(request, timeout=30) as response:
        payload = response.read().decode("utf-8")
    result = json.loads(payload)

    translations = [item["text"] for item in result.get("translations", [])]
    if not translations:
        raise ValueError("번역 결과가 없습니다.")

    return rebuild_text(text, translations)


def split_sentences(text: str) -> list[str]:
    lines = text.splitlines()
    segments: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            segments.append("")
            continue
        parts = re.split(r"(?<=[.!?。！？])\s+", stripped)
        segments.extend(parts)
    return segments


def rebuild_text(original: str, translated_segments: list[str]) -> str:
    lines = original.splitlines()
    output_lines: list[str] = []
    index = 0
    for line in lines:
        stripped = line.strip()
        if not stripped:
            output_lines.append("")
            continue
        parts = re.split(r"(?<=[.!?。！？])\s+", stripped)
        translated_line_parts = translated_segments[index : index + len(parts)]
        index += len(parts)
        output_lines.append(" ".join(translated_line_parts))
    return "\n".join(output_lines)


def extract_term_pairs(data: object) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []

    def walk(obj: object) -> None:
        if isinstance(obj, dict):
            lower_keys = {key.lower(): key for key in obj.keys()}
            source_key = next(
                (lower_keys[key] for key in SOURCE_TERM_KEYS if key in lower_keys),
                None
            )
            target_key = next(
                (lower_keys[key] for key in TARGET_TERM_KEYS if key in lower_keys),
                None
            )
            if source_key and target_key:
                source = str(obj[source_key]).strip()
                target = str(obj[target_key]).strip()
                if source and target:
                    pairs.append((source, target))
            for value in obj.values():
                walk(value)
        elif isinstance(obj, list):
            for item in obj:
                walk(item)

    walk(data)
    return pairs


def apply_term_replacements(text: str, pairs: list[tuple[str, str]]) -> str:
    for source, target in pairs:
        if source and target:
            text = text.replace(source, target)
    return text


def highlight_terms(widget: tk.Text, pairs: list[tuple[str, str]], tag_prefix: str) -> None:
    widget.tag_delete(f"{tag_prefix}_term")
    widget.tag_configure(f"{tag_prefix}_term", background="#fff3c4")
    for source, target in pairs:
        term = source if tag_prefix == "source" else target
        if not term:
            continue
        start = "1.0"
        while True:
            index = widget.search(term, start, stopindex=tk.END)
            if not index:
                break
            end = f"{index}+{len(term)}c"
            widget.tag_add(f"{tag_prefix}_term", index, end)
            start = end


def build_output_path(path: str) -> str:
    base, ext = os.path.splitext(path)
    return f"{base}_translated{ext or '.txt'}"


def main() -> None:
    root = tk.Tk()
    app = LawTranslationApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
