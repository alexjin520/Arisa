#!/usr/bin/env python3
from __future__ import annotations

import argparse
import io
import os
import re
import sys
import threading
import time

import tkinter as tk

import pystray
import pyttsx3
import speech_recognition as sr
from dotenv import load_dotenv
from openai import OpenAI
from PIL import Image, ImageDraw


def create_client() -> OpenAI:
    load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        print("错误: 请在 .env 文件中设置 GROQ_API_KEY")
        print("免费注册获取: https://console.groq.com/keys")
        sys.exit(1)
    return OpenAI(
        api_key=api_key,
        base_url="https://api.groq.com/openai/v1",
    )


def ask_chatgpt(client: OpenAI, question: str, model: str) -> str:
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": "你是一个简洁、准确的中文助手。用清晰的中文回答问题，必要时可以补充英文原文。",
            },
            {"role": "user", "content": question},
        ],
        temperature=0.7,
    )
    return response.choices[0].message.content.strip()


class Speaker:
    def __init__(self) -> None:
        self.engine = pyttsx3.init()
        self.engine.setProperty("rate", 175)

    def say(self, text: str) -> None:
        print(f"[Arisa] {text}")
        self.engine.say(text)
        self.engine.runAndWait()


class ArisaAssistant:
    ARISA_ALIASES = {
        "arisa", "aris", "aresa", "ariza", "eraser", "arise",
        "arrival", "a risa", "a-risa", "阿里萨", "阿利萨",
        "are", "era", "aura", "iris", "arisa's",
    }
    FOLLOWUP_TIMEOUT = 10

    def __init__(
        self,
        wake_word: str = "arisa",
        model: str = "gpt-4o-mini",
        language: str = "zh-CN",
    ) -> None:
        self.wake_word = wake_word.lower()
        self.model = model
        self.language = language
        self.client = create_client()
        self.recognizer = sr.Recognizer()
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.pause_threshold = 1.5
        self.speaker = Speaker()

    def _listen(
        self,
        timeout: float | None = None,
        phrase_limit: float = 12,
        lang_override: str | None = None,
    ) -> str | None:
        with sr.Microphone() as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=0.4)
            try:
                audio = self.recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=phrase_limit,
                )
            except sr.WaitTimeoutError:
                return None

        wav_file = io.BytesIO(audio.get_wav_data())
        wav_file.name = "audio.wav"

        try:
            transcription = self.client.audio.transcriptions.create(
                model="whisper-large-v3-turbo",
                file=wav_file,
                language="zh",
            )
            text = transcription.text.strip()
            if text:
                print(f"[识别]: {text}")
            return text or None
        except Exception as exc:
            print(f"Whisper 识别出错: {exc}")
            return None

    def _contains_wake_word(self, text: str) -> bool:
        normalized = text.lower().strip()
        if self.wake_word in normalized:
            return True
        if self.wake_word == "arisa":
            for alias in self.ARISA_ALIASES:
                if alias in normalized:
                    return True
        return False

    def _wait_for_wake_word(self) -> None:
        print(f"正在监听唤醒词「{self.wake_word}」… (Ctrl+C 退出)")
        print("使用方式: 先说「arisa」，听到提示音后说问题，回答后可直接追问")
        while True:
            text = self._listen(timeout=None, phrase_limit=4)
            if not text:
                continue
            print(f"听到: {text}")
            if self._contains_wake_word(text):
                self._conversation_loop()
            else:
                print("[未检测到唤醒词，继续等待…]")

    def _conversation_loop(self) -> None:
        self.speaker.say("我在听。")
        while True:
            question = self._listen(timeout=self.FOLLOWUP_TIMEOUT, phrase_limit=25)
            if not question:
                print(f"[{self.FOLLOWUP_TIMEOUT} 秒无提问，回到唤醒词模式]")
                self.speaker.say("好的，需要我时再叫我。")
                return
            self._handle_question(question)
            self.speaker.say("还有什么问题吗？")

    def _handle_question(self, question: str) -> None:
        print(f"问题: {question}")
        self.speaker.say("让我想想。")
        try:
            answer = ask_chatgpt(self.client, question, self.model)
        except Exception as exc:
            print(f"调用失败: {exc}")
            self.speaker.say("抱歉，我暂时无法回答这个问题。")
            return

        print(f"\n回答:\n{answer}\n")
        show_answer_popup(question, answer)
        self.speaker.say(answer)
        silence = min(max(len(answer) / 100, 2.0), 8.0)
        print(f"[等待 {silence:.1f} 秒后继续监听…]")
        time.sleep(silence)

    def run(self) -> None:
        self.speaker.say(f"Arisa 已启动。说出 {self.wake_word} 来唤醒我。")
        try:
            self._wait_for_wake_word()
        except KeyboardInterrupt:
            pass


def run_text_mode(wake_word: str, model: str) -> None:
    client = create_client()
    print(f"文本模式已启动。输入「{wake_word} 你的问题」来提问，输入 q 退出。")
    while True:
        try:
            line = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已退出。")
            break
        if not line:
            continue
        if line.lower() in {"q", "quit", "exit"}:
            print("已退出。")
            break
        if wake_word.lower() not in line.lower():
            print(f"请先说出唤醒词「{wake_word}」，例如: {wake_word} Hercules是什么意思")
            continue

        question = line.lower().replace(wake_word.lower(), "", 1).strip(" ,，。！？")
        if not question:
            question = input("请说你的问题: ").strip()
        if not question:
            print("没有收到问题。")
            continue

        print(f"问题: {question}")
        try:
            answer = ask_chatgpt(client, question, model)
            print(f"\n回答:\n{answer}\n")
        except Exception as exc:
            print(f"调用失败: {exc}")


def show_answer_popup(question: str, answer: str) -> None:
    def _show() -> None:
        win = tk.Tk()
        win.title("Arisa")
        win.attributes("-topmost", True)
        win.resizable(True, True)
        win.configure(bg="#1e1e2e")

        screen_w = win.winfo_screenwidth()
        screen_h = win.winfo_screenheight()
        w, h = 480, 320
        win.geometry(f"{w}x{h}+{screen_w - w - 20}+{screen_h - h - 60}")

        tk.Label(win, text=f"问：{question}", bg="#1e1e2e", fg="#cba6f7",
                 font=("Microsoft YaHei", 10, "bold"), wraplength=440,
                 justify="left", anchor="w").pack(fill="x", padx=16, pady=(12, 4))

        frame = tk.Frame(win, bg="#1e1e2e")
        frame.pack(fill="both", expand=True, padx=16, pady=(0, 8))

        scrollbar = tk.Scrollbar(frame)
        scrollbar.pack(side="right", fill="y")

        text = tk.Text(frame, bg="#313244", fg="#cdd6f4", font=("Microsoft YaHei", 10),
                       wrap="word", relief="flat", yscrollcommand=scrollbar.set,
                       padx=8, pady=8)
        text.insert("1.0", answer)
        text.config(state="disabled")
        text.pack(fill="both", expand=True)
        scrollbar.config(command=text.yview)

        tk.Button(win, text="关闭", command=win.destroy, bg="#7c3aed", fg="white",
                  font=("Microsoft YaHei", 10), relief="flat", padx=16, pady=4
                  ).pack(pady=(0, 12))

        win.mainloop()

    threading.Thread(target=_show, daemon=True).start()


def make_tray_icon() -> Image.Image:
    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([4, 4, size - 4, size - 4], fill="#7C3AED")
    draw.text((18, 18), "A", fill="white")
    return img


def run_tray(assistant: ArisaAssistant) -> None:
    def on_quit(icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        icon.stop()
        os._exit(0)

    icon = pystray.Icon(
        "Arisa",
        make_tray_icon(),
        "Arisa 正在监听",
        menu=pystray.Menu(
            pystray.MenuItem("Arisa 正在运行", None, enabled=False),
            pystray.MenuItem("退出", on_quit),
        ),
    )
    icon.run()


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Arisa 语音唤醒助手")
    parser.add_argument("--wake-word", default="arisa", help="唤醒词，默认 arisa")
    parser.add_argument(
        "--model",
        default=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        help="Groq 模型名称",
    )
    parser.add_argument(
        "--language",
        default="zh-CN",
        help="语音识别语言，如 zh-CN 或 en-US",
    )
    parser.add_argument(
        "--text",
        action="store_true",
        help="文本模式：不用麦克风，直接在终端输入问题",
    )
    args = parser.parse_args()

    if args.text:
        run_text_mode(wake_word=args.wake_word, model=args.model)
        return

    assistant = ArisaAssistant(
        wake_word=args.wake_word,
        model=args.model,
        language=args.language,
    )

    t = threading.Thread(target=assistant.run, daemon=True)
    t.start()

    run_tray(assistant)


if __name__ == "__main__":
    main()
