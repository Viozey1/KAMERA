#!/usr/bin/env python3
"""Add selectable, real ONVIF PTZ control paradigms with release-to-stop handling."""
from pathlib import Path

p = Path("source/bulutkamera-work/app/src/main/java/com/bulut/kamera/OnvifPtzActivity.kt")
if not p.exists():
    raise SystemExit("PTZ control modes: OnvifPtzActivity.kt not found")
s = p.read_text(encoding="utf-8")
marker = "BULUT_ONVIF_PTZ_CONTROL_MODES_V1"
if marker in s:
    print("Selectable ONVIF PTZ control modes already installed.")
    raise SystemExit(0)

old = '''        fun ctl(label:String,stop:Boolean=false,x:Float=0f,y:Float=0f,z:Float=0f)=Button(this).apply {
            text=label;setOnClickListener { move(stop,x,y,z) }
        }
        root.addView(ctl("▲",y=0.5f),LinearLayout.LayoutParams(dp(90),dp(52)).apply { gravity=Gravity.CENTER })
        val row=LinearLayout(this).apply { gravity=Gravity.CENTER }
        row.addView(ctl("◀",x=-0.5f),LinearLayout.LayoutParams(dp(90),dp(52)))
        row.addView(ctl("DUR",stop=true),LinearLayout.LayoutParams(dp(90),dp(52)))
        row.addView(ctl("▶",x=0.5f),LinearLayout.LayoutParams(dp(90),dp(52)))
        root.addView(row)
        root.addView(ctl("▼",y=-0.5f),LinearLayout.LayoutParams(dp(90),dp(52)).apply { gravity=Gravity.CENTER })
        val zoom=LinearLayout(this).apply { gravity=Gravity.CENTER }
        zoom.addView(ctl("ZOOM +",z=0.5f),LinearLayout.LayoutParams(dp(130),dp(50)))
        zoom.addView(ctl("ZOOM −",z=-0.5f),LinearLayout.LayoutParams(dp(130),dp(50)))
        root.addView(zoom)
'''
new = '''        val modeTitle=TextView(this).apply {
            text="KONTROL YÖNTEMİ";setTextColor(-1);textSize=13f
            setPadding(0,dp(14),0,dp(5))
        }
        root.addView(modeTitle)
        val modeSpinner=Spinner(this)
        val modeNames=listOf("8 yönlü tuş takımı","Analog joystick","Dairesel yön kontrolü","Dokunmatik yön paneli","Profesyonel konsol")
        modeSpinner.adapter=ArrayAdapter(this,android.R.layout.simple_spinner_dropdown_item,modeNames)
        val prefs=getSharedPreferences("bulut_ptz_controls",MODE_PRIVATE)
        val themePtzMode = BulutThemeStore.active(this).ptzControlStyle
        val initialPtzMode = mapOf("dpad" to 0, "joystick" to 1, "radial" to 2, "touch" to 3, "pro" to 4)[themePtzMode] ?: 0
        modeSpinner.setSelection(initialPtzMode)
        root.addView(modeSpinner,LinearLayout.LayoutParams(-1,dp(50)))
        val controlHost=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL;gravity=Gravity.CENTER_HORIZONTAL }
        root.addView(controlHost,LinearLayout.LayoutParams(-1,-2))
        val ptzTheme = BulutThemeStore.active(this)
        var speed = ptzTheme.ptzSpeedPercent / 100f
        val controlSize = ptzTheme.ptzControlSizeDp
        var lastJoystickSend=0L
        fun commandButton(label:String,x:Float=0f,y:Float=0f,z:Float=0f,round:Boolean=false):Button =
            Button(this).apply {
                text=label
                contentDescription=label
                minWidth=dp(controlSize);minHeight=dp((controlSize * 0.75f).toInt())
                val shape = android.graphics.drawable.GradientDrawable().apply {
                    shape = android.graphics.drawable.GradientDrawable.RECTANGLE
                    cornerRadius = dp(ptzTheme.ptzButtonRadiusDp).toFloat()
                    setColor(when (ptzTheme.ptzPanelStyle) {
                        "transparent" -> android.graphics.Color.TRANSPARENT
                        "outlined" -> android.graphics.Color.TRANSPARENT
                        "glass" -> 0x995A9BEE.toInt()
                        else -> 0xff245fc5.toInt()
                    })
                    if (ptzTheme.ptzPanelStyle == "outlined") setStroke(dp(1), 0xff9ecbff.toInt())
                }
                background = shape
                if(round) backgroundTintList=android.content.res.ColorStateList.valueOf(0xff245fc5.toInt())
                setOnTouchListener { _,event ->
                    when(event.actionMasked) {
                        android.view.MotionEvent.ACTION_DOWN -> { move(false,x*speed,y*speed,z*speed); true }
                        android.view.MotionEvent.ACTION_UP,android.view.MotionEvent.ACTION_CANCEL -> { move(true); true }
                        else -> true
                    }
                }
            }
        fun addZoomControls(target:LinearLayout) {
            val zoom=LinearLayout(this).apply { gravity=Gravity.CENTER }
            zoom.addView(commandButton("ZOOM +",z=0.5f),LinearLayout.LayoutParams(0,dp(50),1f))
            zoom.addView(commandButton("ZOOM −",z=-0.5f),LinearLayout.LayoutParams(0,dp(50),1f))
            target.addView(zoom,LinearLayout.LayoutParams(-1,dp(54)).apply { topMargin=dp(8) })
            target.addView(Button(this).apply { text="DUR";setOnClickListener { move(true) } },
                LinearLayout.LayoutParams(dp(130),dp(48)).apply { topMargin=dp(5) })
        }
        fun joystick(size:Int=220):android.view.View = object:android.view.View(this) {
            private val paint=android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG)
            private var nx=0f
            private var ny=0f
            private fun update(x:Float,y:Float) {
                val radius=(width.coerceAtMost(height)*0.36f).coerceAtLeast(1f)
                nx=((x-width/2f)/radius).coerceIn(-1f,1f)
                ny=((height/2f-y)/radius).coerceIn(-1f,1f)
                invalidate()
            }
            override fun onDraw(canvas:android.graphics.Canvas) {
                super.onDraw(canvas)
                val cx=width/2f;val cy=height/2f
                val radius=(width.coerceAtMost(height)*0.36f).coerceAtLeast(1f)
                paint.style=android.graphics.Paint.Style.FILL
                paint.color=0xff17458f.toInt();canvas.drawCircle(cx,cy,radius,paint)
                paint.style=android.graphics.Paint.Style.STROKE;paint.strokeWidth=dp(2).toFloat()
                paint.color=0xff9ecbff.toInt();canvas.drawCircle(cx,cy,radius,paint)
                paint.style=android.graphics.Paint.Style.FILL
                paint.color=0xff55a5ff.toInt()
                canvas.drawCircle(cx+nx*radius,cy-ny*radius,radius*0.34f,paint)
                paint.color=0xffffffff.toInt()
                paint.textSize=dp(12).toFloat()
                canvas.drawText("PTZ",cx-dp(11),cy+dp(4),paint)
            }
            override fun onTouchEvent(event:android.view.MotionEvent):Boolean {
                when(event.actionMasked) {
                    android.view.MotionEvent.ACTION_DOWN,android.view.MotionEvent.ACTION_MOVE -> {
                        update(event.x,event.y)
                        val now=android.os.SystemClock.uptimeMillis()
                        if(now-lastJoystickSend>=180L) {
                            lastJoystickSend=now
                            move(false,nx*speed,ny*speed,0f)
                        }
                        return true
                    }
                    android.view.MotionEvent.ACTION_UP,android.view.MotionEvent.ACTION_CANCEL -> {
                        nx=0f;ny=0f;invalidate();move(true);performClick();return true
                    }
                }
                return true
            }
            override fun performClick():Boolean { super.performClick();return true }
        }.apply {
            contentDescription="Analog PTZ joystick. Sürükleyerek yön ver, bırakınca durur."
            isFocusable=true
            layoutParams=LinearLayout.LayoutParams(dp(maxOf(size, controlSize * 3)),dp(maxOf(size, controlSize * 3))).apply { gravity=Gravity.CENTER;topMargin=dp(10) }
        }
        fun directionGrid(target:LinearLayout,circular:Boolean=false,large:Boolean=false) {
            val labels=listOf("↖","↑","↗","←","■","→","↙","↓","↘")
            val dirs=listOf(
                Triple(-0.7f,0.7f,0f),Triple(0f,1f,0f),Triple(0.7f,0.7f,0f),
                Triple(-1f,0f,0f),Triple(0f,0f,0f),Triple(1f,0f,0f),
                Triple(-0.7f,-0.7f,0f),Triple(0f,-1f,0f),Triple(0.7f,-0.7f,0f)
            )
            repeat(3) { rowIndex ->
                val row=LinearLayout(this).apply { gravity=Gravity.CENTER }
                repeat(3) { col ->
                    val index=rowIndex*3+col
                    val b=if(index==4) Button(this).apply {
                        text="DUR";minHeight=dp(if(large) 66 else 54);setOnClickListener { move(true) }
                    } else commandButton(labels[index],dirs[index].first,dirs[index].second,round=circular)
                    row.addView(b,LinearLayout.LayoutParams(0,dp(if(large)68 else 58),1f).apply {
                        setMargins(dp(3),dp(3),dp(3),dp(3))
                    })
                }
                target.addView(row,LinearLayout.LayoutParams(-1,-2))
            }
        }
        fun renderMode(index:Int) {
            controlHost.removeAllViews()
            when(index) {
                0 -> directionGrid(controlHost)
                1 -> controlHost.addView(joystick())
                2 -> directionGrid(controlHost,circular=true,large=true)
                3 -> {
                    val up=commandButton("YUKARI",y=1f)
                    val down=commandButton("AŞAĞI",y=-1f)
                    val left=commandButton("SOL",x=-1f)
                    val right=commandButton("SAĞ",x=1f)
                    controlHost.addView(up,LinearLayout.LayoutParams(-1,dp(66)).apply { setMargins(dp(18),dp(6),dp(18),dp(6)) })
                    val middle=LinearLayout(this).apply { gravity=Gravity.CENTER }
                    middle.addView(left,LinearLayout.LayoutParams(0,dp(100),1f).apply { setMargins(dp(4),0,dp(4),0) })
                    middle.addView(Button(this).apply { text="DUR";setOnClickListener { move(true) } },
                        LinearLayout.LayoutParams(0,dp(100),1f).apply { setMargins(dp(4),0,dp(4),0) })
                    middle.addView(right,LinearLayout.LayoutParams(0,dp(100),1f).apply { setMargins(dp(4),0,dp(4),0) })
                    controlHost.addView(middle,LinearLayout.LayoutParams(-1,-2))
                    controlHost.addView(down,LinearLayout.LayoutParams(-1,dp(66)).apply { setMargins(dp(18),dp(6),dp(18),dp(6)) })
                }
                else -> {
                    controlHost.addView(TextView(this).apply {
                        text="HIZ / HASSASİYET";setTextColor(-1);textSize=12f
                    })
                    val speedBar=SeekBar(this).apply {
                        max=100;progress=(speed*100).toInt()
                        setOnSeekBarChangeListener(object:SeekBar.OnSeekBarChangeListener {
                            override fun onProgressChanged(bar:SeekBar?,value:Int,fromUser:Boolean) {
                                if(fromUser) speed=(value.coerceIn(10,100)/100f)
                            }
                            override fun onStartTrackingTouch(bar:SeekBar?) {}
                            override fun onStopTrackingTouch(bar:SeekBar?) {}
                        })
                    }
                    controlHost.addView(speedBar,LinearLayout.LayoutParams(-1,dp(48)))
                    controlHost.addView(joystick(210))
                }
            }
            addZoomControls(controlHost)
        }
        modeSpinner.onItemSelectedListener=object:android.widget.AdapterView.OnItemSelectedListener {
            override fun onNothingSelected(parent:android.widget.AdapterView<*>?) {}
            override fun onItemSelected(parent:android.widget.AdapterView<*>?,view:android.view.View?,position:Int,id:Long) {
                prefs.edit().putInt("mode",position).apply()
                renderMode(position)
            }
        }
        renderMode(modeSpinner.selectedItemPosition)
'''
if s.count(old) != 1:
    raise SystemExit("PTZ control modes: original direction/zoom control block not found uniquely")
s=s.replace(old,new,1)
s=s.replace('    private var profileToken=""','    private var profileToken=""',1)
s += "\n// "+marker+"\n"
p.write_text(s,encoding="utf-8")
print("Installed five selectable PTZ control layouts with analog joystick, speed control, and touch-release STOP.")
