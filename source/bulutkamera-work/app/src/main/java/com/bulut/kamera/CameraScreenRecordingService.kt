package com.bulut.kamera

import android.app.*
import android.content.ContentValues
import android.content.Intent
import android.content.pm.ServiceInfo
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.MediaRecorder
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.net.Uri
import android.os.*
import android.provider.MediaStore

/** Consent-based screen recorder. It captures the visible camera player, not raw RTSP packets. */
class CameraScreenRecordingService:Service() {
    companion object {
        const val ACTION_START="com.bulut.kamera.action.START_SCREEN_RECORDING"
        const val ACTION_STOP="com.bulut.kamera.action.STOP_SCREEN_RECORDING"
        const val EXTRA_RESULT_CODE="projection_result_code"
        const val EXTRA_RESULT_DATA="projection_result_data"
        private const val CHANNEL="bulut_camera_recording"
        private const val NOTIFICATION_ID=7314
    }
    private var projection:MediaProjection?=null
    private var recorder:MediaRecorder?=null
    private var display:VirtualDisplay?=null
    private var uri:Uri?=null
    private var descriptor:ParcelFileDescriptor?=null
    private var recording=false
    private val projectionCallback=object:MediaProjection.Callback(){ override fun onStop(){ finishRecording(); stopSelf() } }
    override fun onBind(intent:Intent?):IBinder?=null

    override fun onStartCommand(intent:Intent?,flags:Int,startId:Int):Int {
        if(intent?.action==ACTION_STOP){finishRecording();stopSelf();return START_NOT_STICKY}
        if(recording)return START_NOT_STICKY
        if(Build.VERSION.SDK_INT<29){stopSelf();return START_NOT_STICKY}
        try {
            createChannel()
            val note=notification()
            startForeground(NOTIFICATION_ID,note,ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
            val code=intent?.getIntExtra(EXTRA_RESULT_CODE,0)?:0
            @Suppress("DEPRECATION")
            val data=if(Build.VERSION.SDK_INT>=33) intent?.getParcelableExtra(EXTRA_RESULT_DATA,Intent::class.java)
                else intent?.getParcelableExtra(EXTRA_RESULT_DATA)
            if(data==null)throw IllegalStateException("Ekran kaydı izni yok.")
            val manager=getSystemService(MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
            projection=manager.getMediaProjection(code,data)
            projection!!.registerCallback(projectionCallback,Handler(Looper.getMainLooper()))
            startCapture()
        } catch(e:Exception) { finishRecording();stopSelf() }
        return START_NOT_STICKY
    }

    private fun startCapture() {
        val dm=resources.displayMetrics
        val w=(dm.widthPixels/2)*2
        val h=(dm.heightPixels/2)*2
        val values=ContentValues().apply {
            put(MediaStore.Video.Media.DISPLAY_NAME,"BulutKamera-"+System.currentTimeMillis()+".mp4")
            put(MediaStore.Video.Media.MIME_TYPE,"video/mp4")
            put(MediaStore.Video.Media.RELATIVE_PATH,Environment.DIRECTORY_MOVIES+"/Bulut Kamera")
            put(MediaStore.Video.Media.IS_PENDING,1)
        }
        uri=contentResolver.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI,values)
            ?:throw IllegalStateException("Video dosyası oluşturulamadı.")
        descriptor=contentResolver.openFileDescriptor(uri!!,"w")
            ?:throw IllegalStateException("Video dosyası açılamadı.")
        val mr=if(Build.VERSION.SDK_INT>=31)MediaRecorder(this) else {
            @Suppress("DEPRECATION")
            MediaRecorder()
        }
        recorder=mr
        mr.setVideoSource(MediaRecorder.VideoSource.SURFACE)
        mr.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
        mr.setVideoEncoder(MediaRecorder.VideoEncoder.H264)
        mr.setVideoSize(w,h)
        mr.setVideoFrameRate(30)
        mr.setVideoEncodingBitRate(5_000_000)
        mr.setOutputFile(descriptor!!.fileDescriptor)
        mr.prepare()
        display=projection!!.createVirtualDisplay("Bulut Kamera video kaydı",w,h,dm.densityDpi,
            DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,mr.surface,null,Handler(Looper.getMainLooper()))
            ?:throw IllegalStateException("Ekran görüntüsü başlatılamadı.")
        mr.start()
        recording=true
        getSharedPreferences("bulut_screen_recording",MODE_PRIVATE).edit().putBoolean("recording",true).apply()
    }

    private fun createChannel() {
        if(Build.VERSION.SDK_INT>=26) getSystemService(NotificationManager::class.java)
            .createNotificationChannel(NotificationChannel(CHANNEL,"Bulut Kamera kayıt",NotificationManager.IMPORTANCE_LOW))
    }
    private fun notification():Notification {
        val stop=Intent(this,CameraScreenRecordingService::class.java).setAction(ACTION_STOP)
        val pi=PendingIntent.getService(this,7315,stop,PendingIntent.FLAG_UPDATE_CURRENT or
            if(Build.VERSION.SDK_INT>=23)PendingIntent.FLAG_IMMUTABLE else 0)
        val b=if(Build.VERSION.SDK_INT>=26)Notification.Builder(this,CHANNEL) else Notification.Builder(this)
        return b.setSmallIcon(android.R.drawable.presence_video_online).setContentTitle("Bulut Kamera kayıt yapıyor")
            .setContentText("Durdurmak için bildirime dokun.").setOngoing(true)
            .addAction(android.R.drawable.ic_media_pause,"Kaydı durdur",pi).build()
    }

    private fun finishRecording() {
        try{display?.release()}catch(_:Exception){};display=null
        try{if(recording)recorder?.stop()}catch(_:Exception){}
        try{recorder?.reset();recorder?.release()}catch(_:Exception){};recorder=null
        try{projection?.stop()}catch(_:Exception){};projection=null
        try{descriptor?.close()}catch(_:Exception){};descriptor=null
        val saved=uri
        if(saved!=null) {
            if(recording) {
                val values=ContentValues().apply{put(MediaStore.Video.Media.IS_PENDING,0)}
                try{contentResolver.update(saved,values,null,null)}catch(_:Exception){}
            } else try{contentResolver.delete(saved,null,null)}catch(_:Exception){}
        }
        uri=null;recording=false
        getSharedPreferences("bulut_screen_recording",MODE_PRIVATE).edit().putBoolean("recording",false).apply()
        if(Build.VERSION.SDK_INT>=24)stopForeground(STOP_FOREGROUND_REMOVE) else {
            @Suppress("DEPRECATION")
            stopForeground(true)
        }
    }
    override fun onDestroy(){finishRecording();super.onDestroy()}
}
