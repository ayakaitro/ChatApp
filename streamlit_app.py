import streamlit as st
import firebase_admin
from firebase_admin import credentials, firestore
import google.generativeai as genai
import os

# --- アプリの基本設定 ---
st.set_page_config(page_title="ドラえもんAIチャット", page_icon="🤖")
st.title("AIチャット - ドラえもん風 📖")
st.caption("会話はデータベースに永久に保存されます。")

# --- FirebaseとGemini APIの初期化 ---
try:
    # StreamlitのSecretsからFirebaseの秘密鍵情報を読み込む
    firebase_creds_dict = st.secrets["firebase_credentials"]
    # 秘密鍵情報を使ってFirebaseを初期化
    if not firebase_admin._apps:
        cred = credentials.Certificate(firebase_creds_dict)
        firebase_admin.initialize_app(cred)
    db = firestore.client()

    # StreamlitのSecretsからGeminiのAPIキーを読み込む
    api_key = st.secrets["gemini_api_key"]
    genai.configure(api_key=api_key)

except Exception as e:
    st.error("初期化に失敗しました。StreamlitのSecrets設定を確認してください。")
    st.error(e)
    st.stop()

# --- 会話履歴の管理 ---
# セッション状態を使って、ユーザーごとの会話履歴を管理
if "messages" not in st.session_state:
    # Firestoreから履歴を読み込む
    doc_ref = db.collection("chat_sessions").document("my_session")
    doc = doc_ref.get()
    if doc.exists:
        st.session_state.messages = doc.to_dict().get("messages", [])
    else:
        st.session_state.messages = []

# --- AIモデルの準備 ---
model = genai.GenerativeModel('gemini-1.5-pro-latest')

# --- UIの表示 ---
# 過去の会話を表示
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# ユーザーからの入力を受け取る
if prompt := st.chat_input("のび太になって、ドラえもんに話しかけよう！"):
    # ユーザーのメッセージをUIとセッション状態に追加
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # AIに送信する会話履歴を作成
    # 注意：Firestoreに保存するデータと、AIに送るデータの形式を合わせる
    ai_history = []
    for msg in st.session_state.messages:
         ai_history.append({"role": msg["role"], "parts": [msg["content"]]})

    # AIとのチャットセッションを開始し、応答を生成
    chat = model.start_chat(history=ai_history)
    response = chat.send_message(prompt, stream=True)

    # AIの返信をUIとセッション状態に追加
    with st.chat_message("assistant"):
        full_response = ""
        placeholder = st.empty()
        for chunk in response:
            full_response += chunk.text
            placeholder.markdown(full_response + "▌")
        placeholder.markdown(full_response)

    st.session_state.messages.append({"role": "assistant", "content": full_response})

    # --- Firestoreに最新の会話履歴を保存 ---
    doc_ref = db.collection("chat_sessions").document("my_session")
    doc_ref.set({"messages": st.session_state.messages})