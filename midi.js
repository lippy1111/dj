const MIDI_MAPPINGS = [
  {
    id: "btnPlay",
    mode: "trigger",
    command: 0x90,
    channels: [1, 2],
    note: 7,
  },
  {
    id: "pad1",
    mode: "hold",
    command: 0x90,
    channels: [6],
    note: 0,
  },
  {
    id: "pad2",
    mode: "hold",
    command: 0x90,
    channels: [6],
    note: 1,
  },
  {
    id: "pad3",
    mode: "hold",
    command: 0x90,
    channels: [6],
    note: 2,
  },
  {
    id: "pad4",
    mode: "hold",
    command: 0x90,
    channels: [6],
    note: 3,
  },
  {
    id: "pad5",
    mode: "hold",
    command: 0x90,
    channels: [7],
    note: 0,
  },
  {
    id: "pad6",
    mode: "hold",
    command: 0x90,
    channels: [7],
    note: 1,
  },
  {
    id: "pad7",
    mode: "hold",
    command: 0x90,
    channels: [7],
    note: 2,
  },
  {
    id: "pad8",
    mode: "hold",
    command: 0x90,
    channels: [7],
    note: 3,
  },
  {
    id: "metronomeBtn",
    mode: "trigger",
    command: 0x90,
    channels: [0],
    note: 1,
    triggerValues: [0],
  },
  {
    id: "micP2",
    mode: "trigger",
    command: 0x90,
    channels: [2],
    note: 10,
    triggerValues: [0],
  },
  {
    id: "micP1",
    mode: "trigger",
    command: 0x90,
    channels: [1],
    note: 10,
    triggerValues: [0],
  },
  {
    id: "cueBtn",
    mode: "trigger",
    command: 0x90,
    channels: [1],
    note: 6,
    triggerValues: [0],
  },
  {
    id: "cueBtn",
    mode: "trigger",
    command: 0x90,
    channels: [2],
    note: 6,
    triggerValues: [0],
  },
];

const MIDI_CC_MAPPINGS = [
  {
    id: "tempoSlider",
    command: 0xB0,
    channels: [1],
    ccMsb: 8,
    ccLsb: 40,
  },
  {
    id: "tempoSlider",
    command: 0xB0,
    channels: [2],
    ccMsb: 8,
    ccLsb: 40,
  },
];

const MIDI_COMBO_MAPPINGS = [

  {
    id: "btnClear",
    mode: "trigger",
    keys: [
      { channel: 2, note: 4 },
      { channel: 2, note: 7 },
    ],
  },
  {
    id: "bgm1",
    mode: "trigger",
    keys: [
      { channel: 2, note: 4 },
      { channel: 7, note: 0 },
    ],
  },
  {
    id: "bgm2",
    mode: "trigger",
    keys: [
      { channel: 2, note: 4 },
      { channel: 7, note: 1 },
    ],
  },
  {
    id: "bgm3",
    mode: "trigger",
    keys: [
      { channel: 2, note: 4 },
      { channel: 7, note: 2 },
    ],
  },
  {
    id: "bgm1",
    mode: "trigger",
    keys: [
      { channel: 1, note: 4 },
      { channel: 6, note: 0 },
    ],
  },
  {
    id: "bgm2",
    mode: "trigger",
    keys: [
      { channel: 1, note: 4 },
      { channel: 6, note: 1 },
    ],
  },
  {
    id: "bgm3",
    mode: "trigger",
    keys: [
      { channel: 1, note: 4 },
      { channel: 6, note: 2 },
    ],
  },
  {
    id: "pad1",
    mode: "hold",
    keys: [
      { channel: 6, note: 0 },
      { channel: 6, note: 1 },
    ],
  },
];

const DEFAULT_COMBO_WINDOW_MS = 200;
const midi14BitState = {};
const activeMidiNotes = new Set();
const activeMidiCombos = new Set();
const activeMidiNoteTimes = new Map();

function initMIDI() {
  if (!navigator.requestMIDIAccess) {
    console.warn("Web MIDI API is not available in this browser.");
    return;
  }

  navigator.requestMIDIAccess({ sysex: false }).then(
    (midiAccess) => {
      const bindInput = (input) => {
        console.log("[MIDI] Connected:", input.name || input.id);
        input.onmidimessage = handleMIDIMessage;
      };

      for (const input of midiAccess.inputs.values()) {
        bindInput(input);
      }

      midiAccess.onstatechange = (event) => {
        if (event.port.type === "input" && event.port.state === "connected") {
          bindInput(event.port);
        }
      };

      console.log("[MIDI] Ready.");
    },
    (error) => {
      console.warn("[MIDI] Access denied or unavailable:", error);
    }
  );
}

function handleMIDIMessage(message) {
  const [status, data1, data2] = message.data;
  const command = status & 0xf0;
  const channel = status & 0x0f;

  console.log("[MIDI]", { status, command, channel, data1, data2 });

  updateActiveMidiNotes(command, channel, data1, data2);

  for (const mapping of MIDI_MAPPINGS) {
    if (!mapping.channels.includes(channel) || data1 !== mapping.note) continue;

    const target = document.getElementById(mapping.id);
    if (!target) continue;

    if (mapping.mode === "trigger") {
      const validValue = Array.isArray(mapping.triggerValues)
        ? mapping.triggerValues.includes(data2)
        : data2 > 0;

      if (command === mapping.command && validValue) {
        target.click();
      }
      continue;
    }

    if (mapping.mode === "hold") {
      if (command === mapping.command && data2 > 0) {
        target.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
        continue;
      }

      if ((command === 0x80 || command === mapping.command) && data2 === 0) {
        target.dispatchEvent(new MouseEvent("mouseup", { bubbles: true }));
      }
    }
  }

  for (const mapping of MIDI_CC_MAPPINGS) {
    if (command !== mapping.command) continue;
    if (!mapping.channels.includes(channel)) continue;

    const slider = document.getElementById(mapping.id);
    if (!slider) continue;

    const min = Number(slider.min || 0);
    const max = Number(slider.max || 127);

    let normalized = null;

    if (typeof mapping.ccMsb === "number" && typeof mapping.ccLsb === "number") {
      if (data1 !== mapping.ccMsb && data1 !== mapping.ccLsb) continue;

      const stateKey = `${mapping.id}:${channel}`;
      const current = midi14BitState[stateKey] || { msb: 0, lsb: 0 };

      if (data1 === mapping.ccMsb) current.msb = data2;
      if (data1 === mapping.ccLsb) current.lsb = data2;

      midi14BitState[stateKey] = current;

      const value14 = (current.msb << 7) | current.lsb;
      normalized = value14 / 16383;
    } else {
      if (data1 !== mapping.cc) continue;
      normalized = data2 / 127;
    }

    const nextValue = min + normalized * (max - min);

    slider.value = String(Math.round(nextValue));
    slider.dispatchEvent(new Event("input", { bubbles: true }));
  }

  for (const mapping of MIDI_COMBO_MAPPINGS) {
    const comboKey = getComboStateKey(mapping);
    const comboWindowMs = mapping.comboWindowMs ?? DEFAULT_COMBO_WINDOW_MS;
    const noteKeys = mapping.keys.map((key) => getMidiNoteKey(key.channel, key.note));
    const isComboPressed = noteKeys.every((noteKey) => activeMidiNotes.has(noteKey));
    const pressTimes = noteKeys.map((noteKey) => activeMidiNoteTimes.get(noteKey)).filter((time) => typeof time === "number");
    const timeSpread = pressTimes.length === noteKeys.length ? Math.max(...pressTimes) - Math.min(...pressTimes) : Number.POSITIVE_INFINITY;
    const isComboActive = isComboPressed && timeSpread <= comboWindowMs;
    const target = document.getElementById(mapping.id);

    if (!target) continue;

    if (mapping.mode === "hold") {
      if (isComboActive && !activeMidiCombos.has(comboKey)) {
        activeMidiCombos.add(comboKey);
        target.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
      }

      if (!isComboActive && activeMidiCombos.has(comboKey)) {
        activeMidiCombos.delete(comboKey);
        target.dispatchEvent(new MouseEvent("mouseup", { bubbles: true }));
      }

      continue;
    }

    if (isComboActive && !activeMidiCombos.has(comboKey)) {
      activeMidiCombos.add(comboKey);
      target.click();
    }

    if (!isComboActive && activeMidiCombos.has(comboKey)) {
      activeMidiCombos.delete(comboKey);
    }
  }
}

function updateActiveMidiNotes(command, channel, note, value) {
  if (command !== 0x90 && command !== 0x80) return;

  const noteKey = getMidiNoteKey(channel, note);

  if (command === 0x90 && value > 0) {
    activeMidiNotes.add(noteKey);
    activeMidiNoteTimes.set(noteKey, performance.now());
    return;
  }

  activeMidiNotes.delete(noteKey);
  activeMidiNoteTimes.delete(noteKey);
}

function getMidiNoteKey(channel, note) {
  return `${channel}:${note}`;
}

function getComboStateKey(mapping) {
  return mapping.keys.map((key) => getMidiNoteKey(key.channel, key.note)).sort().join("+");
}

initMIDI();