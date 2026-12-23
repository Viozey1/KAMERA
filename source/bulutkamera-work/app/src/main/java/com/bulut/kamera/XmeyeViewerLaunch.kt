package com.bulut.kamera

import android.content.Context
import android.content.Intent
import android.os.Binder
import android.os.Bundle
import android.os.IBinder
import android.os.Parcel
import android.os.Process
import android.os.SystemClock

/** One-use, same-UID IPC. Credentials never become Intent strings or saved activity state. */
internal object XmeyeViewerLaunch {
    const val REQUEST = 7542
    const val RESULT_CHANNEL_COUNT = "xmeye.channelCount"
    private const val KEY = "xmeye.session"
    private const val DESCRIPTOR = "com.bulut.kamera.XmeyeViewerLaunch"
    private const val READ = IBinder.FIRST_CALL_TRANSACTION

    data class Session(
        val id: String, val name: String, val uid: String, val username: String,
        val password: String, val channel: Int, val cachedCount: Int,
        val sub: Boolean, val muted: Boolean, val reconnect: Boolean,
        val keepScreen: Boolean, val previewSeconds: Long, val hideRecents: Boolean
    )

    fun intent(context: Context, session: Session): Intent =
        Intent(context, XmeyePlaybackActivity::class.java).putExtras(Bundle().apply {
            putBinder(KEY, object : Binder() {
                private var pending: Session? = session
                private val deadline = SystemClock.elapsedRealtime() + 60_000L
                override fun onTransact(code: Int, data: Parcel, reply: Parcel?, flags: Int): Boolean {
                    if (code != READ) return super.onTransact(code, data, reply, flags)
                    if (Binder.getCallingUid() != Process.myUid() || reply == null) return false
                    data.enforceInterface(DESCRIPTOR)
                    synchronized(this) {
                        val value = pending ?: return false
                        pending = null
                        if (SystemClock.elapsedRealtime() > deadline) return false
                        reply.writeNoException()
                        reply.writeString(value.id)
                        reply.writeString(value.name)
                        reply.writeString(value.uid)
                        reply.writeString(value.username)
                        reply.writeString(value.password)
                        reply.writeInt(value.channel)
                        reply.writeInt(value.cachedCount)
                        reply.writeInt(if (value.sub) 1 else 0)
                        reply.writeInt(if (value.muted) 1 else 0)
                        reply.writeInt(if (value.reconnect) 1 else 0)
                        reply.writeInt(if (value.keepScreen) 1 else 0)
                        reply.writeLong(value.previewSeconds)
                        reply.writeInt(if (value.hideRecents) 1 else 0)
                    }
                    return true
                }
            })
        })

    fun consume(intent: Intent): Session? {
        val token = intent.extras?.getBinder(KEY) ?: return null
        intent.removeExtra(KEY)
        val data = Parcel.obtain()
        val reply = Parcel.obtain()
        return try {
            data.writeInterfaceToken(DESCRIPTOR)
            if (!token.transact(READ, data, reply, 0)) return null
            reply.readException()
            Session(
                reply.readString().orEmpty(), reply.readString().orEmpty(),
                reply.readString().orEmpty(), reply.readString().orEmpty(),
                reply.readString().orEmpty(), reply.readInt(), reply.readInt(),
                reply.readInt() != 0, reply.readInt() != 0, reply.readInt() != 0,
                reply.readInt() != 0, reply.readLong(), reply.readInt() != 0
            ).takeIf { it.id.isNotBlank() && it.uid.isNotBlank() && it.channel in 0..63 }
        } catch (_: Exception) {
            null
        } finally {
            data.recycle()
            reply.recycle()
        }
    }
}
