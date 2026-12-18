from pathlib import Path
ROOT=Path("source/bulutkamera-work/app/src/main")
PKG=ROOT/"java/com/bulut/kamera"
main=PKG/"MainActivity.kt"
s=main.read_text(encoding="utf-8")
old='        control("●","Kayıt") { android.widget.Toast.makeText(this,"Kayıt altyapısı bu sürümde henüz etkin değil.",android.widget.Toast.LENGTH_SHORT).show() }'
new='        control("●","Kayıt") { toggleScreenRecording() }\n        control("▤","Kayıtlar") { startActivity(Intent(this, RecordingLibraryActivity::class.java)) }'
if old in s: s=s.replace(old,new,1)
elif new not in s: raise SystemExit("Recording control anchor missing")
if "private lateinit var screenRecordingLauncher:" not in s:
    a="    private lateinit var playerView: PlayerView\n"
    if s.count(a)!=1: raise SystemExit("Launcher field anchor mismatch")
    s=s.replace(a,a+"    private lateinit var screenRecordingLauncher: androidx.activity.result.ActivityResultLauncher<Intent>\n",1)
if "screenRecordingLauncher = registerForActivityResult" not in s:
    a="        super.onCreate(savedInstanceState)\n"
    code='''        screenRecordingLauncher = registerForActivityResult(
            androidx.activity.result.contract.ActivityResultContracts.StartActivityForResult()
        ) { result ->
            if (result.resultCode == RESULT_OK && result.data != null) {
                val serviceIntent = Intent(this, CameraScreenRecordingService::class.java).apply {
                    action = CameraScreenRecordingService.ACTION_START
                    putExtra(CameraScreenRecordingService.EXTRA_RESULT_CODE, result.resultCode)
                    putExtra(CameraScreenRecordingService.EXTRA_RESULT_DATA, result.data)
                }
                if (Build.VERSION.SDK_INT >= 26) startForegroundService(serviceIntent) else startService(serviceIntent)
                android.widget.Toast.makeText(this, "Ekran kaydı başlatılıyor. Bildirimden durdurabilirsin.", android.widget.Toast.LENGTH_LONG).show()
            } else android.widget.Toast.makeText(this, "Kayıt izni verilmedi.", android.widget.Toast.LENGTH_SHORT).show()
        }
'''
    if s.count(a)!=1: raise SystemExit("super.onCreate anchor mismatch")
    s=s.replace(a,a+code,1)
methods=r'''
    private fun toggleScreenRecording() {
        if (Build.VERSION.SDK_INT < 29) {
            android.widget.Toast.makeText(this, "Video kaydı için Android 10 veya üzeri gerekir.", android.widget.Toast.LENGTH_LONG).show()
            return
        }
        val prefs=getSharedPreferences("bulut_screen_recording", MODE_PRIVATE)
        if (prefs.getBoolean("recording",false)) {
            startService(Intent(this,CameraScreenRecordingService::class.java).setAction(CameraScreenRecordingService.ACTION_STOP))
            android.widget.Toast.makeText(this,"Kayıt durduruluyor.",android.widget.Toast.LENGTH_SHORT).show()
        } else {
            val manager=getSystemService(android.content.Context.MEDIA_PROJECTION_SERVICE) as android.media.projection.MediaProjectionManager
            screenRecordingLauncher.launch(manager.createScreenCaptureIntent())
        }
    }

'''
anchor="    private fun setDetailFullscreen(enabled:Boolean, showControls:Boolean=false) {"
if "private fun toggleScreenRecording()" not in s:
    if s.count(anchor)!=1: raise SystemExit("Recording method anchor mismatch")
    s=s.replace(anchor,methods+anchor,1)
main.write_text(s,encoding="utf-8")

service=PKG/"CameraScreenRecordingService.kt"
svc=r'''package com.bulut.kamera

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
'''
if service.exists() and service.read_text(encoding="utf-8")!=svc: raise SystemExit("Recording service collision")
service.write_text(svc,encoding="utf-8")

library=PKG/"RecordingLibraryActivity.kt"
lib=r'''package com.bulut.kamera

import android.app.*
import android.content.Intent
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Bundle
import android.provider.MediaStore
import android.view.Gravity
import android.widget.*
import java.text.DateFormat
import java.util.Date

class RecordingLibraryActivity:Activity() {
    private lateinit var list:LinearLayout
    override fun onCreate(savedInstanceState:Bundle?) {
        super.onCreate(savedInstanceState)
        val d=resources.displayMetrics.density
        fun dp(v:Int)=(v*d).toInt()
        val root=LinearLayout(this).apply{
            orientation=LinearLayout.VERTICAL;setPadding(dp(18),dp(20),dp(18),dp(20))
            background=GradientDrawable(GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(10,57,130),Color.rgb(18,101,197),Color.rgb(48,145,218)))
        }
        root.addView(TextView(this).apply{text="KAYIT ARŞİVİ";textSize=22f;setTextColor(-1);setTypeface(null,android.graphics.Typeface.BOLD)})
        root.addView(TextView(this).apply{text="Movies / Bulut Kamera klasöründeki videolar.";textSize=13f;setTextColor(0xffdceeff.toInt());setPadding(0,dp(8),0,dp(16))})
        list=LinearLayout(this).apply{orientation=LinearLayout.VERTICAL}
        root.addView(list);setContentView(ScrollView(this).apply{addView(root)})
        load()
    }
    override fun onResume(){super.onResume();if(::list.isInitialized)load()}
    private fun load(){
        list.removeAllViews()
        val d=resources.displayMetrics.density
        fun dp(v:Int)=(v*d).toInt()
        val cols=arrayOf(MediaStore.Video.Media._ID,MediaStore.Video.Media.DISPLAY_NAME,
            MediaStore.Video.Media.DATE_ADDED,MediaStore.Video.Media.SIZE,MediaStore.Video.Media.DURATION,MediaStore.Video.Media.RELATIVE_PATH)
        val where=MediaStore.Video.Media.RELATIVE_PATH+"=? AND "+MediaStore.Video.Media.DISPLAY_NAME+" LIKE ?"
        var count=0
        try{
            contentResolver.query(MediaStore.Video.Media.EXTERNAL_CONTENT_URI,cols,where,
                arrayOf("Movies/Bulut Kamera/","BulutKamera-%"),MediaStore.Video.Media.DATE_ADDED+" DESC")?.use{c->
                while(c.moveToNext()){
                    val id=c.getLong(0);val name=c.getString(1)?: "Video"
                    val date=c.getLong(2)*1000L;val size=c.getLong(3);val duration=c.getLong(4)
                    val uri=Uri.withAppendedPath(MediaStore.Video.Media.EXTERNAL_CONTENT_URI,id.toString())
                    row(name,date,size,duration,uri,::dp);count++
                }
            }
        }catch(e:Exception){list.addView(TextView(this).apply{text="Kayıtlar okunamadı: "+(e.message?: "hata");setTextColor(-1)});return}
        if(count==0)list.addView(TextView(this).apply{
            text="Henüz kayıt yok.\nCanlı kamera ekranındaki Kayıt düğmesine dokun."
            textSize=14f;setTextColor(-1);setPadding(0,dp(18),0,0)
        })
    }
    private fun row(name:String,date:Long,size:Long,duration:Long,uri:Uri,dp:(Int)->Int){
        val card=LinearLayout(this).apply{
            orientation=LinearLayout.VERTICAL;setPadding(dp(14),dp(12),dp(14),dp(12))
            background=GradientDrawable().apply{setColor(Color.argb(42,255,255,255));cornerRadius=dp(16).toFloat();setStroke(dp(1),Color.argb(90,255,255,255))}
        }
        card.addView(TextView(this).apply{text=name;textSize=14f;setTextColor(-1);setTypeface(null,android.graphics.Typeface.BOLD)})
        val seconds=(duration/1000).coerceAtLeast(0)
        val length=String.format(java.util.Locale.US,"%02d:%02d:%02d",seconds/3600,(seconds%3600)/60,seconds%60)
        card.addView(TextView(this).apply{
            text=DateFormat.getDateTimeInstance().format(Date(date))+"  •  "+length+"  •  "+String.format(java.util.Locale.US,"%.1f MB",size/1048576.0)
            textSize=12f;setTextColor(0xffdceeff.toInt());setPadding(0,dp(4),0,dp(8))
        })
        val actions=LinearLayout(this).apply{gravity=Gravity.END}
        actions.addView(TextView(this).apply{
            text="▶ Oynat";setTextColor(-1);setPadding(dp(12),dp(8),dp(12),dp(8))
            setOnClickListener{try{startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(uri,"video/mp4").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION))}
                catch(_:Exception){Toast.makeText(this@RecordingLibraryActivity,"Video oynatıcı bulunamadı.",Toast.LENGTH_LONG).show()}}
        })
        actions.addView(TextView(this).apply{
            text="Paylaş";setTextColor(-1);setPadding(dp(12),dp(8),dp(12),dp(8))
            setOnClickListener{try{
                val send=Intent(Intent.ACTION_SEND).apply{type="video/mp4";putExtra(Intent.EXTRA_STREAM,uri);addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)}
                startActivity(Intent.createChooser(send,"Kamera kaydını paylaş"))
            }catch(_:Exception){Toast.makeText(this@RecordingLibraryActivity,"Paylaşım açılamadı.",Toast.LENGTH_LONG).show()}}
        })
        actions.addView(TextView(this).apply{
            text="Sil";setTextColor(0xffffdddd.toInt());setPadding(dp(12),dp(8),dp(12),dp(8))
            setOnClickListener{AlertDialog.Builder(this@RecordingLibraryActivity).setMessage("Bu video silinsin mi?")
                .setPositiveButton("Sil"){_,_->contentResolver.delete(uri,null,null);load()}.setNegativeButton("Vazgeç",null).show()}
        })
        card.addView(actions);list.addView(card,LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=dp(10)})
    }
}
'''
library.write_text(lib,encoding="utf-8")

manifest=ROOT/"AndroidManifest.xml"
m=manifest.read_text(encoding="utf-8")
if "android.permission.FOREGROUND_SERVICE_MEDIA_PROJECTION" not in m:
    a='    <uses-permission android:name="android.permission.INTERNET" />\n'
    if m.count(a)!=1:raise SystemExit("Manifest permission anchor mismatch")
    m=m.replace(a,a+'    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />\n    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PROJECTION" />\n',1)
if ".CameraScreenRecordingService" not in m:
    a='        <activity android:name=".CameraBackupActivity" android:exported="false" />\n'
    if m.count(a)!=1:raise SystemExit("Manifest service anchor mismatch")
    m=m.replace(a,a+'        <activity android:name=".RecordingLibraryActivity" android:exported="false" />\n        <service android:name=".CameraScreenRecordingService" android:exported="false" android:foregroundServiceType="mediaProjection" />\n',1)
manifest.write_text(m,encoding="utf-8")
print("Added MediaProjection video recording and archive.")
