package com.ytplayer.app

import android.Manifest
import android.content.pm.PackageManager
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.darkColorScheme
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.lifecycle.viewmodel.compose.viewModel

class MainActivity : ComponentActivity() {

    private val askAudio = registerForActivityResult(ActivityResultContracts.RequestPermission()) { }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            askAudio.launch(Manifest.permission.RECORD_AUDIO)
        }
        setContent {
            MaterialTheme(
                colorScheme = darkColorScheme(
                    primary = Accent,
                    onPrimary = Color(0xFF0C1A13),
                    secondary = Accent2,
                    background = Color(0xFF121214),
                    onBackground = TextMain,
                    surface = Color(0xFF171719),
                    onSurface = TextMain,
                    surfaceVariant = Color(0xFF1A1A1C),
                    onSurfaceVariant = TextDim,
                )
            ) {
                Surface(Modifier.fillMaxSize(), color = Color(0xFF121214)) {
                    val vm: PlayerVm = viewModel()
                    App(vm)
                }
            }
        }
    }
}
