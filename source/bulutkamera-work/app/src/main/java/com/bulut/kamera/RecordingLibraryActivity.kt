package com.bulut.kamera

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
                intArrayOf(Color.rgb(239,246,253),Color.rgb(230,241,252),Color.rgb(220,235,250)))
        }
        root.addView(TextView(this).apply{text="KAYIT ARŞİVİ";textSize=22f;setTextColor(Color.rgb(18,54,92));setTypeface(null,android.graphics.Typeface.BOLD)})
        root.addView(TextView(this).apply{text="Movies / Bulut Kamera klasöründeki videolar.";textSize=13f;setTextColor(0xff405b79.toInt());setPadding(0,dp(8),0,dp(16))})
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
        }catch(e:Exception){list.addView(TextView(this).apply{text="Kayıtlar okunamadı: "+(e.message?: "hata");setTextColor(Color.rgb(18,54,92))});return}
        if(count==0)list.addView(TextView(this).apply{
            text="Henüz kayıt yok.\nCanlı kamera ekranındaki Kayıt düğmesine dokun."
            textSize=14f;setTextColor(Color.rgb(18,54,92));setPadding(0,dp(18),0,0)
        })
    }
    private fun row(name:String,date:Long,size:Long,duration:Long,uri:Uri,dp:(Int)->Int){
        val card=LinearLayout(this).apply{
            orientation=LinearLayout.VERTICAL;setPadding(dp(14),dp(12),dp(14),dp(12))
            background=GradientDrawable().apply{setColor(Color.rgb(255,255,255));cornerRadius=dp(16).toFloat();setStroke(dp(1),Color.rgb(195,218,241))}
        }
        card.addView(TextView(this).apply{text=name;textSize=14f;setTextColor(Color.rgb(18,54,92));setTypeface(null,android.graphics.Typeface.BOLD)})
        val seconds=(duration/1000).coerceAtLeast(0)
        val length=String.format(java.util.Locale.US,"%02d:%02d:%02d",seconds/3600,(seconds%3600)/60,seconds%60)
        card.addView(TextView(this).apply{
            text=DateFormat.getDateTimeInstance().format(Date(date))+"  •  "+length+"  •  "+String.format(java.util.Locale.US,"%.1f MB",size/1048576.0)
            textSize=12f;setTextColor(0xff405b79.toInt());setPadding(0,dp(4),0,dp(8))
        })
        val actions=LinearLayout(this).apply{gravity=Gravity.END}
        actions.addView(TextView(this).apply{
            text="▶ Oynat";setTextColor(Color.rgb(18,54,92));setPadding(dp(12),dp(8),dp(12),dp(8))
            setOnClickListener{try{startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(uri,"video/mp4").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION))}
                catch(_:Exception){Toast.makeText(this@RecordingLibraryActivity,"Video oynatıcı bulunamadı.",Toast.LENGTH_LONG).show()}}
        })
        actions.addView(TextView(this).apply{
            text="Paylaş";setTextColor(Color.rgb(18,54,92));setPadding(dp(12),dp(8),dp(12),dp(8))
            setOnClickListener{try{
                val send=Intent(Intent.ACTION_SEND).apply{type="video/mp4";putExtra(Intent.EXTRA_STREAM,uri);addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)}
                startActivity(Intent.createChooser(send,"Kamera kaydını paylaş"))
            }catch(_:Exception){Toast.makeText(this@RecordingLibraryActivity,"Paylaşım açılamadı.",Toast.LENGTH_LONG).show()}}
        })
        actions.addView(TextView(this).apply{
            text="Sil";setTextColor(0xffffdddd.toInt());setPadding(dp(12),dp(8),dp(12),dp(8))
            setOnClickListener{AlertDialog.Builder(this@RecordingLibraryActivity, R.style.BulutDialog).setMessage("Bu video silinsin mi?")
                .setPositiveButton("Sil"){_,_->contentResolver.delete(uri,null,null);load()}.setNegativeButton("Vazgeç",null).show()}
        })
        card.addView(actions);list.addView(card,LinearLayout.LayoutParams(-1,-2).apply{bottomMargin=dp(10)})
    }

    override fun onContentChanged() {
        super.onContentChanged()
        BulutVisualSystem.apply(this)
    }
}
