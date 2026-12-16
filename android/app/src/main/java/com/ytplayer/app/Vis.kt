package com.ytplayer.app

import android.media.audiofx.Visualizer
import kotlin.math.abs
import kotlin.math.log2
import kotlin.math.max
import kotlin.math.min
import kotlin.math.pow
import kotlin.math.sin
import kotlin.math.sqrt

/**
 * Zvuk pro vizualizer: spektrum pasem 0..1 z prehravace.
 * Kdyz Android spektrum neda, pouzije se nahradni animace.
 */
class VisEngine {
    companion object {
        const val N = 44
        const val MIN_V = 0.045f
    }

    @Volatile
    var targets = FloatArray(N) { MIN_V }
        private set

    private var visualizer: Visualizer? = null
    private var session = -1
    private var lastReal = 0L
    private var startedAt = System.currentTimeMillis()

    /** Zacne snimat zvuk z dane audio session. */
    fun attach(sessionId: Int) {
        if (sessionId <= 0 || sessionId == session) return
        detach()
        session = sessionId
        try {
            val v = Visualizer(sessionId)
            val range = Visualizer.getCaptureSizeRange()
            val size = range[1].coerceAtMost(1024)
            v.captureSize = size
            v.setDataCaptureListener(object : Visualizer.OnDataCaptureListener {
                override fun onWaveFormDataCapture(
                    vis: Visualizer?, waveform: ByteArray?, samplingRate: Int,
                ) = Unit

                override fun onFftDataCapture(
                    vis: Visualizer?, fft: ByteArray?, samplingRate: Int,
                ) {
                    if (fft == null) return
                    targets = spectrumFromFft(fft, samplingRate)
                    lastReal = System.currentTimeMillis()
                }
            }, Visualizer.getMaxCaptureRate(), false, true)
            v.enabled = true
            visualizer = v
        } catch (e: Exception) {
            visualizer = null
        }
    }

    fun detach() {
        try {
            visualizer?.enabled = false
            visualizer?.release()
        } catch (e: Exception) {
            // nic se nedeje
        }
        visualizer = null
        session = -1
        lastReal = 0L
    }

    /**
     * Urovne pro kresleni. Kdyz 0,5 s neprisel zvuk, kresli se dekorace,
     * aby sloupce nezmrzly.
     */
    fun levels(playing: Boolean): FloatArray {
        val now = System.currentTimeMillis()
        if (playing && now - lastReal > 500) {
            targets = synth((now - startedAt) / 1000.0)
        }
        if (!playing) {
            targets = FloatArray(N) { MIN_V }
        }
        return targets
    }

    private fun synth(t: Double): FloatArray {
        val out = FloatArray(N)
        for (i in 0 until N) {
            val x = i.toDouble() / N
            val a = 0.5 + 0.5 * sin(t * 2.1 + i * 0.42)
            val b = 0.5 + 0.5 * sin(t * 3.7 + i * 0.17 + 1.3)
            val v = (0.55 * a + 0.45 * b) * (1.0 - 0.55 * x)
            out[i] = max(0.02, min(1.0, v)).toFloat()
        }
        return out
    }

    /** FFT z Visualizeru (jednotky dB) -> 44 pasem 0..1. */
    private fun spectrumFromFft(fft: ByteArray, sampleRate: Int): FloatArray {
        val out = FloatArray(N) { 0f }
        val bins = fft.size / 2
        if (bins < 8) return out
        val sr = max(8000, sampleRate).toDouble()
        val maxHz = min(16000.0, sr / 2.0)
        val mags = DoubleArray(bins)
        for (i in 0 until bins) {
            val re = fft[2 * i].toDouble()
            val im = fft[2 * i + 1].toDouble()
            mags[i] = sqrt(re * re + im * im)
        }
        for (b in 0 until N) {
            val f0 = 45.0 * (maxHz / 45.0).pow(b.toDouble() / N)
            val f1 = 45.0 * (maxHz / 45.0).pow((b + 1).toDouble() / N)
            val i0 = max(1, (f0 * bins / (sr / 2.0)).toInt())
            val i1 = min(bins - 1, max(i0, (f1 * bins / (sr / 2.0)).toInt()))
            var sum = 0.0
            var cnt = 0
            for (i in i0..i1) {
                sum += mags[i] * mags[i]
                cnt++
            }
            if (cnt == 0) continue
            val rms = sqrt(sum / cnt)
            val db = 20.0 * log2(rms + 1e-9) / log2(10.0)
            // vyssi pasma maji mene energie: sklon +4,5 dB za oktavu
            val tilt = 4.5 * log2(max(1.0, f0 / 45.0))
            val v = (db + tilt + 66.0) / 60.0
            out[b] = v.coerceIn(0.0, 1.0).toFloat()
        }
        return out
    }

    /** Hlasitost pro male sloupce u hrajici skladby. */
    fun pulse(phase: Int): FloatArray {
        val out = FloatArray(4)
        val shapes = floatArrayOf(0.35f, 0.75f, 0.5f, 0.9f)
        for (i in 0 until 4) {
            val k = ((phase / 10.0) + i * 0.31) % 1.0
            val f = abs(1.0 - 2.0 * k)
            out[i] = (0.16 + 0.62 * shapes[i] * (0.3 + 0.7 * f)).toFloat()
        }
        return out
    }
}
