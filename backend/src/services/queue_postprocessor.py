from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Speaker = Literal["customer", "ai", "agent"]
Sentiment = Literal["pos", "neu", "neg"]


@dataclass(frozen=True)
class TranscriptTurn:
    t: str
    spk: Speaker
    text: str
    hi: bool = False


@dataclass(frozen=True)
class QueueExtraction:
    needs_human: bool
    reason: str
    department: str
    priority: str
    sentiment: Sentiment
    summary: str
    signals: list[str] = field(default_factory=list)
    ai_bullets: list[str] = field(default_factory=list)
    recommended_action: str | None = None
    transcript: list[TranscriptTurn] = field(default_factory=list)
    diagnostics: dict[str, object] = field(default_factory=dict)

    @property
    def is_urgent(self) -> bool:
        return self.priority == "urgent"

    def metadata(self) -> dict[str, object]:
        return {
            "postprocessing": {
                "version": "deterministic-v1",
                "needs_human": self.needs_human,
                "recommended_action": self.recommended_action,
                "ai_bullets": self.ai_bullets,
                "signals": self.signals,
                "transcript": [
                    {"t": turn.t, "spk": turn.spk, "text": turn.text, "hi": turn.hi}
                    for turn in self.transcript
                ],
                "diagnostics": self.diagnostics,
            }
        }


class TranscriptQueuePostprocessor:
    """Deterministic first pass for turning stored call transcripts into queue context."""

    NEGATIVE_TERMS = (
        "angry",
        "unacceptable",
        "frustrated",
        "complaint",
        "third time",
        "3rd time",
        "nobody",
        "no callback",
        "leaving a review",
        "bad review",
        "competitor",
        "manager",
    )
    POSITIVE_TERMS = ("thanks", "thank you", "perfect", "great", "confirmed", "sounds good")
    HUMAN_TERMS = (
        "call back",
        "callback",
        "advisor",
        "manager",
        "quote",
        "warranty",
        "loaner",
        "replacement car",
        "tow",
        "roadside",
        "complaint",
        "urgent",
        "today",
        "not next week",
        "competitor",
        "review",
        "parts",
        "backorder",
        "test drive",
        "lease",
        "leasing",
    )
    RESOLVED_TERMS = ("booked", "confirmed", "resolved", "see you", "thank you", "thanks")

    def extract(
        self,
        *,
        transcript_text: str | None,
        transcript_json: dict[str, Any] | list[Any] | None,
        analysis_summary: str | None,
        call_analysis: dict[str, Any] | None,
        disconnection_reason: str | None = None,
    ) -> QueueExtraction:
        turns = self._turns(transcript_json=transcript_json, transcript_text=transcript_text)
        text = self._combined_text(turns=turns, fallback=transcript_text)
        lower = text.lower()
        summary = self._summary(analysis_summary=analysis_summary, turns=turns, text=text)
        department = self._department(lower)
        reason = self._reason(lower)
        sentiment = self._sentiment(lower=lower, call_analysis=call_analysis)
        signals = self._signals(lower)
        priority = "urgent" if self._is_urgent(lower=lower, signals=signals) else "normal"
        needs_human = self._needs_human(
            lower=lower,
            reason=reason,
            priority=priority,
            disconnection_reason=disconnection_reason,
        )
        bullets = self._bullets(
            reason=reason,
            summary=summary,
            department=department,
            signals=signals,
            needs_human=needs_human,
        )
        recommended_action = self._recommended_action(
            reason=reason,
            department=department,
            needs_human=needs_human,
            priority=priority,
        )
        highlighted = [
            TranscriptTurn(t=turn.t, spk=turn.spk, text=turn.text, hi=self._highlight(turn.text))
            for turn in turns
        ]

        return QueueExtraction(
            needs_human=needs_human,
            reason=reason,
            department=department,
            priority=priority,
            sentiment=sentiment,
            summary=summary,
            signals=signals,
            ai_bullets=bullets,
            recommended_action=recommended_action,
            transcript=highlighted,
            diagnostics={
                "turn_count": len(turns),
                "source": "transcript_json" if transcript_json else "transcript_text",
            },
        )

    def _turns(
        self,
        *,
        transcript_json: dict[str, Any] | list[Any] | None,
        transcript_text: str | None,
    ) -> list[TranscriptTurn]:
        if isinstance(transcript_json, list):
            turns = [
                self._turn_from_mapping(item) for item in transcript_json if isinstance(item, dict)
            ]
            return [turn for turn in turns if turn.text]
        if isinstance(transcript_json, dict):
            raw_turns = transcript_json.get("turns") or transcript_json.get("transcript")
            if isinstance(raw_turns, list):
                turns = [
                    self._turn_from_mapping(item) for item in raw_turns if isinstance(item, dict)
                ]
                return [turn for turn in turns if turn.text]
        if not transcript_text:
            return []
        parsed: list[TranscriptTurn] = []
        for line in transcript_text.splitlines():
            clean = line.strip()
            if not clean:
                continue
            speaker, _, body = clean.partition(":")
            if body:
                parsed.append(TranscriptTurn(t="", spk=self._speaker(speaker), text=body.strip()))
            else:
                parsed.append(TranscriptTurn(t="", spk="customer", text=clean))
        return parsed

    def _turn_from_mapping(self, item: dict[str, Any]) -> TranscriptTurn:
        text = str(item.get("text") or item.get("content") or item.get("message") or "").strip()
        return TranscriptTurn(
            t=self._timestamp(item),
            spk=self._speaker(
                str(item.get("spk") or item.get("role") or item.get("speaker") or "")
            ),
            text=text,
        )

    @classmethod
    def _timestamp(cls, item: dict[str, Any]) -> str:
        for key in ("t", "time", "timestamp"):
            value = item.get(key)
            if value is not None and str(value).strip():
                return str(value).strip()

        words = item.get("words")
        if isinstance(words, list):
            for word in words:
                if not isinstance(word, dict):
                    continue
                start = word.get("start")
                if isinstance(start, int | float) and start >= 0:
                    return cls._format_seconds(float(start))
                if isinstance(start, str) and start.strip():
                    try:
                        seconds = float(start)
                    except ValueError:
                        continue
                    if seconds >= 0:
                        return cls._format_seconds(seconds)
        return ""

    @staticmethod
    def _format_seconds(seconds: float) -> str:
        return f"{seconds:.3f}".rstrip("0").rstrip(".")

    @staticmethod
    def _speaker(value: str) -> Speaker:
        lowered = value.lower()
        if "agent" in lowered and "ai" not in lowered:
            return "agent"
        if "assistant" in lowered or "ai" in lowered or "bot" in lowered:
            return "ai"
        return "customer"

    @staticmethod
    def _combined_text(*, turns: list[TranscriptTurn], fallback: str | None) -> str:
        if turns:
            return " ".join(turn.text for turn in turns)
        return fallback or ""

    @staticmethod
    def _summary(
        *,
        analysis_summary: str | None,
        turns: list[TranscriptTurn],
        text: str,
    ) -> str:
        if analysis_summary:
            return analysis_summary.strip()[:500]
        customer_turns = [turn.text for turn in turns if turn.spk == "customer"]
        source = customer_turns[0] if customer_turns else text
        source = " ".join(source.split())
        if len(source) <= 220:
            return source or "Call transcript captured; postprocessing found limited detail."
        return source[:217].rstrip() + "..."

    def _department(self, lower: str) -> str:
        sales_terms = ("lease", "leasing", "test drive", "quote", "audi q", "sales")
        if any(term in lower for term in sales_terms):
            return "Sales"
        if any(term in lower for term in ("part", "mirror", "backorder", "stock", "assembly")):
            return "Parts"
        return "Service"

    @staticmethod
    def _reason(lower: str) -> str:
        if any(term in lower for term in ("roadside", "tow", "won't start", "wont start")):
            return "Roadside assistance"
        complaint_terms = ("complaint", "unacceptable", "manager", "third time", "3rd time")
        if any(term in lower for term in complaint_terms):
            return "Complaint"
        if any(term in lower for term in ("no callback", "call back", "callback")):
            return "Callback request"
        if any(term in lower for term in ("test drive", "lease", "leasing", "buyout")):
            return "Sales lead"
        if any(term in lower for term in ("quote", "configuration", "budget")):
            return "Quote request"
        if any(term in lower for term in ("warranty", "covered", "coolant leak")):
            return "Warranty inquiry"
        if any(term in lower for term in ("part", "mirror", "backorder", "stock")):
            return "Parts inquiry"
        if any(term in lower for term in ("ready", "status", "eta", "pickup")):
            return "Status query"
        if any(term in lower for term in ("book", "appointment", "schedule", "service")):
            return "Booking request"
        return "Inbound call"

    def _sentiment(
        self,
        *,
        lower: str,
        call_analysis: dict[str, Any] | None,
    ) -> Sentiment:
        if call_analysis:
            value = call_analysis.get("user_sentiment") or call_analysis.get("sentiment")
            if isinstance(value, str):
                normalized = value.lower()
                if normalized in {"negative", "neg"}:
                    return "neg"
                if normalized in {"positive", "pos"}:
                    return "pos"
        if any(term in lower for term in self.NEGATIVE_TERMS):
            return "neg"
        if any(term in lower for term in self.POSITIVE_TERMS):
            return "pos"
        return "neu"

    @staticmethod
    def _signals(lower: str) -> list[str]:
        checks = (
            ("competitor-mention", ("competitor", "bmw", "wroblewski", "wróblewski")),
            ("review-risk", ("review", "google")),
            ("repeat-contact", ("third time", "3rd time", "again", "nobody")),
            ("comeback", ("same symptom", "noise is back", "returned")),
            ("roadside", ("roadside", "shoulder", "tow", "won't start", "wont start")),
            ("loaner-needed", ("loaner", "replacement car")),
            ("warranty-eligible", ("warranty", "covered")),
            ("backorder", ("backorder",)),
            ("booking-ready", ("book it", "booked", "confirmed")),
            ("qualified-lead", ("lease", "leasing", "test drive", "quote")),
            ("time-sensitive", ("today", "within", "eta", "urgent")),
        )
        signals: list[str] = []
        for signal, terms in checks:
            if any(term in lower for term in terms):
                signals.append(signal)
        return signals

    @staticmethod
    def _is_urgent(*, lower: str, signals: list[str]) -> bool:
        urgent_signals = {"review-risk", "roadside", "comeback"}
        urgent_terms = ("urgent", "today", "unacceptable", "manager", "competitor")
        return bool(urgent_signals.intersection(signals)) or any(
            term in lower for term in urgent_terms
        )

    def _needs_human(
        self,
        *,
        lower: str,
        reason: str,
        priority: str,
        disconnection_reason: str | None,
    ) -> bool:
        if priority == "urgent":
            return True
        normal_disconnects = {"user_hangup", "agent_hangup"}
        if disconnection_reason and disconnection_reason.lower() not in normal_disconnects:
            return True
        if reason in {
            "Callback request",
            "Complaint",
            "Roadside assistance",
            "Sales lead",
            "Quote request",
            "Warranty inquiry",
            "Parts inquiry",
        }:
            return True
        if any(term in lower for term in self.HUMAN_TERMS):
            return True
        if "book" in lower or "appointment" in lower:
            return not any(term in lower for term in self.RESOLVED_TERMS)
        return False

    @staticmethod
    def _bullets(
        *,
        reason: str,
        summary: str,
        department: str,
        signals: list[str],
        needs_human: bool,
    ) -> list[str]:
        bullets = [summary]
        if signals:
            rendered_signals = ", ".join(signal.replace("-", " ") for signal in signals[:4])
            bullets.append(f"Signals detected: {rendered_signals}.")
        bullets.append(f"Routed to {department} based on transcript intent: {reason.lower()}.")
        if needs_human:
            bullets.append("Recommended action: staff review or customer follow-up required.")
        else:
            bullets.append("No human action required; keep this call in customer history only.")
        return bullets

    @staticmethod
    def _recommended_action(
        *,
        reason: str,
        department: str,
        needs_human: bool,
        priority: str,
    ) -> str | None:
        if not needs_human:
            return None
        urgency = " immediately" if priority == "urgent" else ""
        if reason == "Roadside assistance":
            return "Confirm tow/loaner status and send the customer an ETA."
        if reason == "Complaint":
            return f"{department} manager or advisor should call the customer{urgency}."
        if reason == "Callback request":
            return f"Call the customer back{urgency} and log the outcome."
        if reason in {"Sales lead", "Quote request"}:
            return "Prepare the requested sales follow-up and contact the customer."
        if reason == "Warranty inquiry":
            return "Review warranty eligibility and offer a diagnostic appointment."
        if reason == "Parts inquiry":
            return "Confirm part availability, price, and installation timing."
        return f"{department} should review the transcript and decide the next action."

    def _highlight(self, text: str) -> bool:
        lower = text.lower()
        return any(term in lower for term in (*self.NEGATIVE_TERMS, *self.HUMAN_TERMS))
