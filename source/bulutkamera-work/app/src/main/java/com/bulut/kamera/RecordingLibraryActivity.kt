package com.bulut.kamera

import android.app.*
import android.content.Intent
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
        val root=BulutUi.screen(this)
        root.addView(BulutUi.label(this,"KAYIT ARŞİVİ",22f,bold=true))
        root.addView(BulutUi.label(this,"Movies / Bulut Kamera klasöründeki videolar.",13f,BulutTokens.textMuted,padT=8f,padB=16f))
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
        }catch(e:Exception){list.addView(BulutUi.label(this,"Kayıtlar okunamadı: "+(e.message?: "hata")));return}
        if(count==0)list.addView(BulutUi.label(this,"Henüz kayıt yok.\nCanlı kamera ekranındaki Kayıt düğmesine dokun.",14f,padT=18f))
    }
    private fun row(name:String,date:Long,size:Long,duration:Long,uri:Uri,dp:(Int)->Int){
        val card=BulutUi.card(this,padH=14f,padV=12f)
        card.addView(BulutUi.label(this,name,14f,bold=true))
        val seconds=(duration/1000).coerceAtLeast(0)
        val length=String.format(java.util.Locale.US,"%02d:%02d:%02d",seconds/3600,(seconds%3600)/60,seconds%60)
        card.addView(BulutUi.label(this,DateFormat.getDateTimeInstance().format(Date(date))+"  •  "+length+"  •  "+String.format(java.util.Locale.US,"%.1f MB",size/1048576.0),
            12f,BulutTokens.textMuted,padT=4f,padB=8f))
        val actions=LinearLayout(this).apply{gravity=Gravity.END}
        actions.addView(BulutUi.label(this,"▶ Oynat",padL=12f,padT=8f,padR=12f,padB=8f).apply{
            setOnClickListener{try{startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(uri,"video/mp4").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION))}
                catch(_:Exception){Toast.makeText(this@RecordingLibraryActivity,"Video oynatıcı bulunamadı.",Toast.LENGTH_LONG).show()}}
        })
        actions.addView(BulutUi.label(this,"Paylaş",padL=12f,padT=8f,padR=12f,padB=8f).apply{
            setOnClickListener{try{
                val send=Intent(Intent.ACTION_SEND).apply{type="video/mp4";putExtra(Intent.EXTRA_STREAM,uri);addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)}
                startActivity(Intent.createChooser(send,"Kamera kaydını paylaş"))
            }catch(_:Exception){Toast.makeText(this@RecordingLibraryActivity,"Paylaşım açılamadı.",Toast.LENGTH_LONG).show()}}
        })
        actions.addView(BulutUi.label(this,"Sil",padL=12f,padT=8f,padR=12f,padB=8f).apply{
            setOnClickListener{BulutUi.dialog(this@RecordingLibraryActivity).setMessage("Bu video silinsin mi?")
                .setPositiveButton("Sil"){_,_->contentResolver.delete(uri,null,null);load()}.setNegativeButton("Vazgeç",null).show()}
        })
        card.addView(actions);list.addView(card,LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=dp(10)})
    }

    override fun onContentChanged() {
        super.onContentChanged()
        BulutVisualSystem.apply(this)
    }
}
