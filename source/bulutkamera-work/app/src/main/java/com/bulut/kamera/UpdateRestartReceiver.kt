package com.bulut.kamera

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build

/** Reopen a user-initiated in-app update without depending on the old process. */
class UpdateRestartReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != Intent.ACTION_MY_PACKAGE_REPLACED || !wasInstalledBySelf(context)) return
        val updatedAt = lastUpdateTime(context)
        if (updatedAt <= 0L || restartPrefs(context).getLong(KEY_OPENED_AT, 0L) == updatedAt) return

        val reopen = Intent(context, MainActivity::class.java).apply {
            action = ACTION_REOPEN
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        }

        // The installer may block background Activity launches on modern Android.
        // Leave a user-controlled route back to the existing splash when permitted.
        try {
            postReopenNotification(context, reopen)
        } catch (e: Exception) {
            android.util.Log.w("UpdateRestart", "Update notification unavailable", e)
        }
        try {
            context.startActivity(reopen)
        } catch (e: Exception) {
            android.util.Log.w("UpdateRestart", "Automatic reopening unavailable", e)
        }
    }

    private fun wasInstalledBySelf(context: Context): Boolean = try {
        val pm = context.packageManager
        if (Build.VERSION.SDK_INT >= 30) {
            val source = pm.getInstallSourceInfo(context.packageName)
            source.initiatingPackageName == context.packageName ||
                source.installingPackageName == context.packageName
        } else {
            @Suppress("DEPRECATION")
            pm.getInstallerPackageName(context.packageName) == context.packageName
        }
    } catch (_: Exception) {
        false
    }

    private fun postReopenNotification(context: Context, reopen: Intent) {
        if (Build.VERSION.SDK_INT >= 33 &&
            context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) return
        val manager = context.getSystemService(NotificationManager::class.java) ?: return
        if (!manager.areNotificationsEnabled()) return
        val pending = PendingIntent.getActivity(
            context, 742, reopen,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )
        val builder = if (Build.VERSION.SDK_INT >= 26) {
            manager.createNotificationChannel(NotificationChannel(
                CHANNEL, "Uygulama güncellemeleri", NotificationManager.IMPORTANCE_HIGH
            ))
            Notification.Builder(context, CHANNEL)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(context)
        }
        @Suppress("DEPRECATION")
        manager.notify(NOTIFICATION_ID, builder
            .setSmallIcon(android.R.drawable.stat_sys_download_done)
            .setContentTitle("Bulut Kamera güncellendi")
            .setContentText("Uygulamaya devam etmek için dokun.")
            .setContentIntent(pending)
            .setAutoCancel(true)
            .build())
    }

    companion object {
        const val ACTION_REOPEN = "com.bulut.kamera.app.UPDATE_REOPEN"
        private const val CHANNEL = "update_restart"
        private const val NOTIFICATION_ID = 742
        private const val KEY_OPENED_AT = "opened_update_time"

        private fun restartPrefs(context: Context) =
            context.getSharedPreferences("update_restart", Context.MODE_PRIVATE)

        @Suppress("DEPRECATION")
        private fun lastUpdateTime(context: Context): Long = try {
            context.packageManager.getPackageInfo(context.packageName, 0).lastUpdateTime
        } catch (_: Exception) {
            0L
        }

        fun markOpened(context: Context) {
            val updatedAt = lastUpdateTime(context)
            val prefs = restartPrefs(context)
            if (updatedAt > 0L && prefs.getLong(KEY_OPENED_AT, 0L) != updatedAt) {
                prefs.edit().putLong(KEY_OPENED_AT, updatedAt).apply()
            }
            context.getSystemService(NotificationManager::class.java)?.cancel(NOTIFICATION_ID)
        }
    }
}
