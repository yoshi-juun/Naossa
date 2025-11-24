document.addEventListener('DOMContentLoaded', () => {
    const experimentContainer = document.querySelector('.experiment-container');
    if (!experimentContainer) return;

    // --- DOM Elements ---
    const trialCounter = document.getElementById('trial-counter');
    const stimulusArea = document.getElementById('stimulus-area');
    const stimulusImage = document.getElementById('stimulus-image');
    const stimulusText = document.getElementById('stimulus-text');
    const standbyArea = document.getElementById('standby-area');
    const standbyMessage = document.getElementById('standby-message');
    const controlButton = document.getElementById('control-button');
    const micStatusEl = document.getElementById('mic-status');
    const voiceStatusEl = document.getElementById('voice-status');

    // --- State ---
    let state = 'standby'; // standby -> waiting_voice -> speaking
    let stimuli = [];
    let currentTrialIndex = 0;
    let t1_startTime = null;
    let t2_voiceTime = null;

    const audioMonitor = {
        stream: null,
        context: null,
        analyser: null,
        dataArray: null,
        rafId: null,
        ready: false,
        threshold: 0.02,
        minConsecutiveHits: 3,
        consecutiveHits: 0,
    };

    const STATUS_VARIANTS = ['status-pill--info', 'status-pill--success', 'status-pill--warning', 'status-pill--error'];

    const setStatus = (element, message, variant = 'info', visible = true) => {
        if (!element) return;
        element.textContent = message;
        STATUS_VARIANTS.forEach(cls => element.classList.remove(cls));
        element.classList.add(`status-pill--${variant}`);
        if (visible) {
            element.classList.remove('hidden');
        } else {
            element.classList.add('hidden');
        }
    };

    const resolveAssetPath = (path) => {
        if (!path) return '';
        if (/^https?:\/\//.test(path) || path.startsWith('/')) {
            return path;
        }
        return `/${path.replace(/^\/+/, '')}`;
    };

    // --- Microphone Helpers ---
    const setupMicrophone = async () => {
        if (audioMonitor.ready) return;
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            setStatus(micStatusEl, 'このブラウザはマイク入力に対応していません。', 'error');
            controlButton.disabled = true;
            throw new Error('Microphone not supported');
        }

        try {
            audioMonitor.stream = await navigator.mediaDevices.getUserMedia({
                audio: {
                    echoCancellation: false,
                    noiseSuppression: false,
                    autoGainControl: false,
                },
            });
            audioMonitor.context = new (window.AudioContext || window.webkitAudioContext)();
            const source = audioMonitor.context.createMediaStreamSource(audioMonitor.stream);
            audioMonitor.analyser = audioMonitor.context.createAnalyser();
            audioMonitor.analyser.fftSize = 2048;
            audioMonitor.analyser.smoothingTimeConstant = 0.4;
            audioMonitor.dataArray = new Float32Array(audioMonitor.analyser.fftSize);
            source.connect(audioMonitor.analyser);
            audioMonitor.ready = true;
            setStatus(micStatusEl, 'マイク準備完了', 'success');
        } catch (error) {
            console.error('Microphone setup failed', error);
            if (error.name === 'NotAllowedError') {
                setStatus(micStatusEl, 'マイク利用が拒否されました。ブラウザ設定を確認してください。', 'error');
            } else {
                setStatus(micStatusEl, `マイクを利用できません: ${error.message}`, 'error');
            }
            controlButton.disabled = true;
            throw error;
        }
    };

    const ensureMicrophoneReady = async () => {
        if (audioMonitor.ready) return true;
        try {
            await setupMicrophone();
            return audioMonitor.ready;
        } catch (error) {
            return false;
        }
    };

    const stopVoiceMonitoring = () => {
        if (audioMonitor.rafId) {
            cancelAnimationFrame(audioMonitor.rafId);
            audioMonitor.rafId = null;
        }
        audioMonitor.consecutiveHits = 0;
    };

    const startVoiceMonitoring = async () => {
        if (!audioMonitor.ready || !audioMonitor.analyser) return;

        if (audioMonitor.context.state === 'suspended') {
            await audioMonitor.context.resume();
        }

        stopVoiceMonitoring();
        audioMonitor.consecutiveHits = 0;

        const detect = () => {
            audioMonitor.analyser.getFloatTimeDomainData(audioMonitor.dataArray);
            let sumSquares = 0;
            for (let i = 0; i < audioMonitor.dataArray.length; i += 1) {
                const sample = audioMonitor.dataArray[i];
                sumSquares += sample * sample;
            }
            const rms = Math.sqrt(sumSquares / audioMonitor.dataArray.length);

            if (rms > audioMonitor.threshold) {
                audioMonitor.consecutiveHits += 1;
                if (audioMonitor.consecutiveHits >= audioMonitor.minConsecutiveHits && !t2_voiceTime) {
                    t2_voiceTime = new Date();
                    setStatus(voiceStatusEl, '発話を検知しました', 'success', true);
                    state = 'speaking';
                    stopVoiceMonitoring();
                    return;
                }
            } else {
                audioMonitor.consecutiveHits = 0;
            }

            audioMonitor.rafId = requestAnimationFrame(detect);
        };

        detect();
    };

    const resetVoiceStatus = () => {
        setStatus(voiceStatusEl, '発話検知を待機中...', 'warning', false);
    };

    // --- Main Logic ---
    const initializeExperiment = async () => {
        try {
            const response = await fetch('/api/stimuli');
            if (!response.ok) throw new Error('Failed to fetch stimuli');
            stimuli = await response.json();
            
            if (stimuli.length > 0) {
                updateUIForStandby();
                setupMicrophone().catch(() => {});
            } else {
                standbyArea.innerHTML = '<p>Error: No stimuli found in the database.</p>';
                controlButton.disabled = true;
            }
        } catch (error) {
            console.error(error);
            standbyArea.innerHTML = `<p>Error initializing experiment: ${error.message}</p>`;
            controlButton.disabled = true;
        }
    };

    const updateUIForStandby = () => {
        state = 'standby';
        stimulusArea.classList.add('hidden');
        standbyArea.classList.remove('hidden');
        if (standbyMessage) {
            standbyMessage.textContent = `準備ができたら、開始ボタンまたはスペースキーを押してください。 (${currentTrialIndex + 1}/${stimuli.length})`;
        }
        trialCounter.textContent = `Trial ${currentTrialIndex + 1} / ${stimuli.length}`;
        controlButton.textContent = '開始';
        controlButton.disabled = false;
        stopVoiceMonitoring();
        resetVoiceStatus();
    };
    
    const startTrial = async () => {
        if (state !== 'standby' || currentTrialIndex >= stimuli.length) return;

        const micReady = await ensureMicrophoneReady();
        if (!micReady) {
            return;
        }

        state = 'waiting_voice';
        t1_startTime = new Date();
        t2_voiceTime = null;

        const currentStimulus = stimuli[currentTrialIndex];
        stimulusImage.src = resolveAssetPath(currentStimulus.image_path);
        stimulusText.textContent = currentStimulus.text_en;
        
        stimulusArea.classList.remove('hidden');
        standbyArea.classList.add('hidden');
        controlButton.textContent = '終了';
        setStatus(voiceStatusEl, '発話を待機しています...', 'warning', true);

        await startVoiceMonitoring();
    };

    const endTrial = async () => {
        if (state !== 'waiting_voice' && state !== 'speaking') return;
        
        const t3_finishTime = new Date();
        stopVoiceMonitoring();

        const durationTotalSec = (t3_finishTime - t1_startTime) / 1000;
        const durationThinkingSec = t2_voiceTime ? (t2_voiceTime - t1_startTime) / 1000 : null;
        const durationSpeakingSec = t2_voiceTime ? (t3_finishTime - t2_voiceTime) / 1000 : null;
        
        controlButton.disabled = true;
        
        const trialData = {
            stimulus_id: stimuli[currentTrialIndex].id,
            trial_index: currentTrialIndex + 1,
            t1_started_at: t1_startTime.toISOString(),
            t2_first_voice_at: t2_voiceTime ? t2_voiceTime.toISOString() : null,
            t3_finished_at: t3_finishTime.toISOString(),
            duration_total_sec: durationTotalSec,
            duration_thinking_sec: durationThinkingSec,
            duration_speaking_sec: durationSpeakingSec,
        };
        
        try {
            const response = await fetch('/api/trial/save', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(trialData),
            });
            if (!response.ok) throw new Error('Failed to save trial data.');

            currentTrialIndex += 1;
            if (currentTrialIndex < stimuli.length) {
                updateUIForStandby();
            } else {
                window.location.href = '/results';
            }

        } catch (error) {
            console.error(error);
            setStatus(voiceStatusEl, 'データ保存に失敗しました。ページを更新してください。', 'error', true);
            standbyArea.innerHTML = `<p>Error saving data: ${error.message}. Please refresh and try again.</p>`;
            standbyArea.classList.remove('hidden');
            stimulusArea.classList.add('hidden');
        }
    };

    const handleAction = () => {
        if (state === 'standby') {
            startTrial();
        } else if (state === 'waiting_voice' || state === 'speaking') {
            endTrial();
        }
    };

    // --- Event Listeners ---
    controlButton.addEventListener('click', handleAction);
    document.addEventListener('keydown', (e) => {
        if (e.code === 'Space' && controlButton.disabled === false) {
            e.preventDefault();
            handleAction();
        }
    });

    // --- Initialization ---
    initializeExperiment();
});
