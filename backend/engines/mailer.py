import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timezone
from ..config import load_config


async def send_email(
    to_email: str,
    subject: str,
    body_text: str,
    body_html: str = "",
) -> dict:
    """Send email via SMTP."""
    config = load_config()
    smtp_host = config.get("smtp_host", "smtp.gmail.com")
    smtp_port = int(config.get("smtp_port", 587))
    smtp_user = config.get("smtp_user", "")
    smtp_pass = config.get("smtp_pass", "")

    if not smtp_user or not smtp_pass or not to_email:
        return {"success": False, "error": "SMTP設定が不完全です。設定画面でSMTP情報を入力してください。"}

    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = smtp_user
        msg["To"] = to_email
        msg["Subject"] = subject

        msg.attach(MIMEText(body_text, "plain", "utf-8"))
        if body_html:
            msg.attach(MIMEText(body_html, "html", "utf-8"))

        server = smtplib.SMTP(smtp_host, smtp_port, timeout=15)
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.send_message(msg)
        server.quit()

        return {"success": True, "message": "メール送信完了"}
    except smtplib.SMTPAuthenticationError:
        return {"success": False, "error": "SMTP認証失敗。ユーザー名とパスワードを確認してください。"}
    except Exception as e:
        return {"success": False, "error": f"メール送信失敗: {str(e)}"}


async def send_daily_report(to_email: str) -> dict:
    """Generate and send daily report email."""
    from ..analytics.collector import get_dashboard_summary
    from ..llm.cost_optimizer import get_cost_summary

    summary = await get_dashboard_summary()
    cost = get_cost_summary()
    today = datetime.now(timezone.utc).strftime("%Y年%m月%d日")

    body_text = f"""Short Video Maker 日次レポート [{today}]

=== 動画生成・投稿実績 ===
YouTube: {summary.get('youtube', {}).get('video_count', 0)}本
総視聴回数: {summary.get('youtube', {}).get('total_views', 0)}

=== DeepSeek APIコスト ===
本日: ${cost['today_cost']:.4f}
累計: ${cost['total_cost']:.4f}
推定月額: ${cost['estimated_monthly']:.4f}

=== システム健全性 ===
詳細はダッシュボードの診断画面をご確認ください。
"""

    body_html = f"""<html><body style="font-family:sans-serif;max-width:600px">
<h2>Short Video Maker 日次レポート</h2><p>{today}</p>
<h3>動画生成・投稿実績</h3>
<table><tr><td>YouTube</td><td>{summary.get('youtube', {}).get('video_count', 0)}本</td></tr>
<tr><td>総視聴回数</td><td>{summary.get('youtube', {}).get('total_views', 0)}</td></tr></table>
<h3>DeepSeek APIコスト</h3>
<p>本日: ${cost['today_cost']:.4f} | 累計: ${cost['total_cost']:.4f} | 推定月額: ${cost['estimated_monthly']:.4f}</p>
</body></html>"""

    return await send_email(to_email, f"[ShortVideoMaker] 日次レポート {today}", body_text, body_html)


async def send_error_alert(to_email: str, error_type: str, message: str) -> dict:
    """Send error alert email."""
    now = datetime.now(timezone.utc).isoformat()
    body = f"""Short Video Maker エラー通知

エラー種別: {error_type}
発生時刻: {now}
内容: {message}

ダッシュボードで詳細を確認してください。
"""
    return await send_email(to_email, f"[ShortVideoMaker] エラー: {error_type}", body)


async def send_horizontal_alert(to_email: str, workspace_id: str, count: int) -> dict:
    """Send horizontal video accumulation alert."""
    body = f"""Short Video Maker 横動画蓄積通知

ワークスペースID: {workspace_id}
蓄積本数: {count}本

まとめ動画の作成をお勧めします。ダッシュボードから作成・投稿を実行してください。
"""
    return await send_email(to_email, f"[ShortVideoMaker] 横動画が{count}本蓄積されました", body)
