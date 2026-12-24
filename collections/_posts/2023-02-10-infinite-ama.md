---
layout: page
title: Infinite AMA
date: 2023-02-10
summary: A ChatGPT that answers questions just like me.
categories: chatbot llm
permalink: infinite-ama
---

A thing built by me to amuse you.

<section id="app">
  <div id="intro">
    <div>
      <strong><svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"></circle><path d="M12 2v2"></path><path d="M12 20v2"></path><path d="m4.93 4.93 1.41 1.41"></path><path d="m17.66 17.66 1.41 1.41"></path><path d="M2 12h2"></path><path d="M20 12h2"></path><path d="m6.34 17.66-1.41 1.41"></path><path d="m19.07 4.93-1.41 1.41"></path></svg> Examples</strong>
      <button value="What do you think of ChatGPT?">"What do you think of ChatGPT?" →</button>
      <button value="What's your job?">"What's your job?" →</button>
      <button value="How do I build this AMA app in Modal?">"How do I build this AMA app in Modal?" →</button>
    </div>
    <div>
      <strong><svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" d="M3.75 13.5l10.5-11.25L12 10.5h8.25L9.75 21.75 12 13.5H3.75z"></path></svg> Capabilities</strong>
      <span>Remembers what user said earlier in the conversation.</span>
      <span>Allows user to provide follow-up corrections.</span>
      <span>Trained to decline inappropriate requests.</span>
    </div>
    <div>
      <strong><svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="11.4" y1="17" x2="12.60" y2="17"></line></svg> Limitations</strong>
      <span>May faithfully reproduce my mistakes, or unfaithfully represent my true thoughts.</span>
      <span>Constrained by OpenAI's lame but understandble corporate-friendly answer filtering.</span>
      <span>Trained on one man's knowledge and writing. I can't answer everything.</span>
    </div>
  </div>

  <div id="messages" role="log"></div>
  <template id="user-icon"><svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"></path><circle cx="12" cy="7" r="4"></circle></svg></template>
  <template id="bot-icon"><svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#9aee86" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="10" rx="2"></rect><circle cx="12" cy="5" r="2"></circle><path d="M12 7v4"></path><line x1="8" y1="16" x2="8" y2="16"></line><line x1="16" y1="16" x2="16" y2="16"></line></svg></template>
  <div id="typing" role="status" hidden>Jonathon's bot is typing...</div>
  <div id="ama-error" role="alert" hidden>
    <button aria-label="Dismiss">×</button>
    <strong>Error:</strong> <span></span>
  </div>
  <form>
    <input type="text" placeholder="Ask me anything, anytime" aria-label="Question" required>
    <button type="submit" aria-label="Send question"><svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"></line><polygon points="22 2 15 22 11 13 2 9 22 2"></polygon></svg></button>
  </form>
</section>

<style>
  #app { line-height: 1.4; }
  #app svg { flex-shrink: 0; width: 24px; height: 24px; }
  #intro:not([hidden]) {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 1rem;
    margin-top: 2rem;
  }
  #intro > div { display: grid; grid-template-rows: auto repeat(3, 1fr); gap: 1rem; }
  #intro strong { display: flex; align-items: center; justify-content: center; gap: .5rem; }
  #intro button, #intro span {
    display: flex;
    align-items: center;
    padding: 1rem;
    min-height: 5rem;
    box-sizing: border-box;
    background: #f4f4f5;
    border-radius: .375rem;
    font-size: .875rem;
    text-align: left;
  }
  #intro button:hover { background: #e4e4e7; }
  @media (max-width: 36em) {
    #intro:not([hidden]) { grid-template-columns: 1fr; }
    #intro button, #intro span { min-height: 0; }
  }
  #messages > div, #app form { display: flex; align-items: center; gap: 1rem; padding: .5rem; }
  #messages .bubble {
    flex: 1;
    min-width: 0;
    border: 1px solid #d4d4d8;
    border-radius: .5rem;
    padding: .5rem;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
  #messages .bot { background: #f4f4f5; }
  #messages .markdown { white-space: normal; }
  #messages p { font-size: inherit; }
  #messages p:last-child { margin: 0; }
  #typing, #ama-error { padding: .5rem; margin: .5rem; border-radius: .375rem; }
  #typing { background: #dbeafe; color: #1d4ed8; }
  #ama-error { background: #fee2e2; color: #b91c1c; }
  #ama-error button { float: right; padding: 0 .5rem; background: transparent; }
  #app form { margin: 3rem 0 5rem; border-radius: .375rem; box-shadow: 0 0 10px #0002; }
  #app input { margin: 0; min-width: 0; flex: 1; font-size: 1rem; background: transparent; border: none; }
  #app form button { display: flex; background: #1c1917; color: white; border-radius: .25rem; padding: .5rem; }
  #app form button:hover { background: #2563eb; }
</style>

<script defer src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
<script type="module">
  const form = document.querySelector('#app form');
  const input = form.querySelector('input');
  const send = form.querySelector('button');
  const intro = document.getElementById('intro');
  const typing = document.getElementById('typing');
  const error = document.getElementById('ama-error');
  const history = [];

  for (const button of intro.querySelectorAll('button')) {
    button.onclick = () => {
      input.value = button.value;
      input.focus();
    };
  }
  error.querySelector('button').onclick = () => error.hidden = true;

  function addMessage(text, role) {
    const row = document.createElement('div');
    const icon = document.getElementById(role + '-icon').content.cloneNode(true);
    const bubble = document.createElement('div');
    bubble.className = 'bubble ' + role;
    if (role === 'bot' && window.marked && bubble.setHTML) {
      bubble.setHTML(marked.parse(text));
      bubble.classList.add('markdown');
    } else {
      bubble.textContent = text;
    }
    row.append(icon, bubble);
    document.getElementById('messages').append(row);
  }

  form.addEventListener('submit', async event => {
    event.preventDefault();
    const text = input.value.trim();
    if (!text || send.disabled) return;
    intro.hidden = error.hidden = true;
    typing.hidden = false;
    send.disabled = true;
    input.value = '';
    addMessage(text, 'user');
    try {
      const response = await fetch('https://thundergolfer--infinite-ama.modal.run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, history }),
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}. Please try again.`);
      const body = await response.json();
      if (body.error || typeof body.answer !== 'string') throw new Error(body.error || 'No answer received.');
      addMessage(body.answer, 'bot');
      history.push([text, body.answer]);
    } catch (err) {
      error.querySelector('span').textContent = err.message;
      error.hidden = false;
    } finally {
      typing.hidden = true;
      send.disabled = false;
      input.focus();
    }
  });
</script>

{% include subscribe.html %}
