/* Minimal Streamlit Components v1 bridge for JSON values only. */
"use strict";

const StreamlitBridge = (() => {
  const API_VERSION = 1;
  const RENDER_EVENT = "streamlit:render";
  const events = new EventTarget();
  let lastHeight = null;

  function sendBackMsg(type, data = {}) {
    window.parent.postMessage(
      { isStreamlitMessage: true, type, ...data },
      "*"
    );
  }

  function onMessageEvent(event) {
    const data = event.data || {};
    if (data.type !== RENDER_EVENT) return;
    events.dispatchEvent(
      new CustomEvent(RENDER_EVENT, {
        detail: {
          args: data.args || {},
          disabled: Boolean(data.disabled),
          theme: data.theme || null,
        },
      })
    );
  }

  function setComponentReady() {
    window.addEventListener("message", onMessageEvent);
    sendBackMsg("streamlit:componentReady", { apiVersion: API_VERSION });
  }

  function setComponentValue(value) {
    sendBackMsg("streamlit:setComponentValue", {
      value,
      dataType: "json",
    });
  }

  function setFrameHeight(height) {
    const nextHeight = Math.ceil(
      height ?? Math.max(
        document.body.scrollHeight,
        document.documentElement.scrollHeight
      )
    );
    if (nextHeight === lastHeight) return;
    lastHeight = nextHeight;
    sendBackMsg("streamlit:setFrameHeight", { height: nextHeight });
  }

  return { API_VERSION, RENDER_EVENT, events, setComponentReady, setComponentValue, setFrameHeight };
})();

window.StreamlitBridge = StreamlitBridge;
