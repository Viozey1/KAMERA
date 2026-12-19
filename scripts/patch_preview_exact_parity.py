from pathlib import Path

base = Path("source/bulutkamera-work/app/src/main")
kt = base / "java/com/bulut/kamera/MainActivity.kt"
s = kt.read_text(encoding="utf-8")

res = base / "res/drawable"
res.mkdir(parents=True, exist_ok=True)
(res / "ic_cloud_camera_mark.xml").write_text("""<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="64dp" android:height="64dp" android:viewportWidth="64" android:viewportHeight="64">
    <path android:fillColor="#FFFFFFFF" android:pathData="M18,47h29a12,12 0,0 0,1 -24a17,17 0,0 0,-32 -2a13,13 0,0 0,2 26z"/>
    <path android:fillColor="#FF1764B8" android:pathData="M34,27a8,8 0,1 0,0 16a8,8 0,0 0,0 -16z"/>
    <path android:fillColor="#FF9DD8FF" android:pathData="M34,31a4,4 0,1 0,0 8a4,4 0,0 0,0 -8z"/>
</vector>
""", encoding="utf-8")
(res / "ic_cloud_camera_outline.xml").write_text("""<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="100dp" android:height="78dp" android:viewportWidth="100" android:viewportHeight="78">
    <path android:fillColor="#00000000" android:strokeColor="#FFFFFFFF" android:strokeWidth="4"
        android:strokeLineCap="round" android:strokeLineJoin="round"
        android:pathData="M26,64h48a18,18 0,0 0,2 -36a27,27 0,0 0,-50 -4a20,20 0,0 0,0 40z"/>
    <path android:fillColor="#00000000" android:strokeColor="#FFFFFFFF" android:strokeWidth="4"
        android:pathData="M51,32a12,12 0,1 0,0 24a12,12 0,0 0,0 -24z"/>
    <path android:fillColor="#FFFFFFFF" android:pathData="M51,39a5,5 0,1 0,0 10a5,5 0,0 0,0 -10z"/>
</vector>
""", encoding="utf-8")

old_header = """            val icon = android.widget.ImageView(this@MainActivity).apply {
                setImageResource(R.drawable.ic_launcher)
                scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
            }
            addView(icon, LinearLayout.LayoutParams((46*density).toInt(), (46*density).toInt()))"""
new_header = """            val logo = FrameLayout(this@MainActivity).apply {
                background = GradientDrawable().apply {
                    setColor(Color.argb(34,255,255,255)); cornerRadius=14f*density
                }
                addView(android.widget.ImageView(this@MainActivity).apply {
                    setImageResource(R.drawable.ic_cloud_camera_mark)
                    scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
                }, FrameLayout.LayoutParams((29*density).toInt(), (29*density).toInt(), android.view.Gravity.CENTER))
            }
            addView(logo, LinearLayout.LayoutParams((42*density).toInt(), (42*density).toInt()))"""
if old_header not in s:
    raise SystemExit("Preview header logo block not found")
s = s.replace(old_header, new_header, 1)

old_empty = """            val icon = android.widget.ImageView(this@MainActivity).apply {
                setImageResource(R.drawable.ic_launcher)
                scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
                alpha = 0.92f
            }
            addView(icon, LinearLayout.LayoutParams((84*density).toInt(), (84*density).toInt()).apply { bottomMargin=(16*density).toInt() })"""
new_empty = """            val icon = android.widget.ImageView(this@MainActivity).apply {
                setImageResource(R.drawable.ic_cloud_camera_outline)
                scaleType = android.widget.ImageView.ScaleType.FIT_CENTER
                alpha = 0.92f
            }
            addView(icon, LinearLayout.LayoutParams((78*density).toInt(), (62*density).toInt()).apply { bottomMargin=(18*density).toInt() })"""
if old_empty not in s:
    raise SystemExit("Preview empty-state icon block not found")
s = s.replace(old_empty, new_empty, 1)
s = s.replace('screen.addView(emptyHomeView, FrameLayout.LayoutParams(-1,-2,android.view.Gravity.CENTER).apply { topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt(); leftMargin=(22*density).toInt(); rightMargin=(22*density).toInt() })',
              'screen.addView(emptyHomeView, FrameLayout.LayoutParams((270*density).toInt(),-2,android.view.Gravity.CENTER).apply { topMargin=(78*density).toInt(); bottomMargin=(102*density).toInt() })', 1)

old_shot = """        shot.addView(TextView(this).apply {
            text = "◉"; textSize = 58f; gravity = android.view.Gravity.CENTER
            setTextColor(Color.rgb(173,224,255)); alpha=0.9f
        }, FrameLayout.LayoutParams(-1,-1))"""
new_shot = """        // Layered lens artwork mirrors the approved CSS camera-shot illustration.
        shot.addView(View(this).apply {
            background=GradientDrawable().apply { shape=GradientDrawable.OVAL; setColor(Color.argb(20,255,255,255)); setStroke(dp(1),Color.argb(45,255,255,255)) }
        }, FrameLayout.LayoutParams(dp(82),dp(82),android.view.Gravity.CENTER))
        shot.addView(View(this).apply {
            background=GradientDrawable().apply { shape=GradientDrawable.OVAL; setColor(Color.rgb(10,59,130)); setStroke(dp(2),Color.argb(75,255,255,255)) }
        }, FrameLayout.LayoutParams(dp(62),dp(62),android.view.Gravity.CENTER))
        shot.addView(View(this).apply {
            background=GradientDrawable().apply { shape=GradientDrawable.OVAL; setColor(Color.rgb(23,104,184)); setStroke(dp(3),Color.argb(110,255,255,255)) }
        }, FrameLayout.LayoutParams(dp(42),dp(42),android.view.Gravity.CENTER))
        shot.addView(View(this).apply {
            background=GradientDrawable().apply { shape=GradientDrawable.OVAL; setColor(Color.rgb(115,202,255)); setStroke(dp(2),Color.argb(130,255,255,255)) }
        }, FrameLayout.LayoutParams(dp(18),dp(18),android.view.Gravity.CENTER))"""
if old_shot not in s:
    raise SystemExit("Preview camera lens block not found")
s = s.replace(old_shot, new_shot, 1)

s = s.replace('orientation=LinearLayout.VERTICAL; setPadding(dp(12),dp(11),dp(12),dp(10))',
              'orientation=LinearLayout.VERTICAL; setPadding(dp(13),dp(12),dp(13),dp(14))', 1)
s = s.replace('text="Bağlantı profili kayıtlı"; textSize=9f;',
              'text="Bağlantı bilgileri kaydedildi"; textSize=11f;', 1)
s = s.replace('text=if(profile.isP2p) "P2P" else "IP"; textSize=9f;',
              'text=if(profile.isP2p) "P2P" else "IP"; textSize=10f;', 1)

start = s.find('        val actions=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL; gravity=android.view.Gravity.END;')
if start < 0:
    raise SystemExit("Extra favorite/delete card actions not found")
end_marker = "        meta.addView(actions)\n"
end = s.find(end_marker, start)
if end < 0:
    raise SystemExit("Extra card actions end marker not found")
s = s[:start] + s[end + len(end_marker):]

old_detail_body = """        body.addView(detailHeader)
        body.addView(detailViewer,LinearLayout.LayoutParams(-1,0,1f).apply { bottomMargin=dp(10) })
        body.addView(statusView,LinearLayout.LayoutParams(-1,-2))
        body.addView(detailControls)
        body.addView(detailInfo,LinearLayout.LayoutParams(-1,-2).apply { topMargin=dp(6); bottomMargin=dp(8) })
        body.addView(connectBtn,LinearLayout.LayoutParams(-1,dp(48)))"""
new_detail_body = """        body.addView(detailHeader)
        val viewerHeight = maxOf(dp(190), minOf((resources.displayMetrics.heightPixels*0.48f).toInt(),
            (resources.displayMetrics.widthPixels-dp(36))*10/16))
        body.addView(detailViewer,LinearLayout.LayoutParams(-1,viewerHeight).apply { bottomMargin=dp(18) })
        body.addView(detailControls)
        body.addView(detailInfo,LinearLayout.LayoutParams(-1,-2).apply { topMargin=dp(6); bottomMargin=dp(8) })
        statusView.visibility=View.GONE
        connectBtn.visibility=View.GONE"""
if old_detail_body not in s:
    raise SystemExit("Camera detail layout block not found")
s = s.replace(old_detail_body, new_detail_body, 1)

old_fullscreen = """        if(!enabled) {
            detailHeader.visibility=View.VISIBLE; detailControls.visibility=View.VISIBLE
            detailInfo.visibility=View.VISIBLE; statusView.visibility=View.VISIBLE; connectBtn.visibility=View.VISIBLE
            detailOverlay.setBackground(GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(Color.rgb(11,62,145),Color.rgb(18,101,197),Color.rgb(67,165,238))))
            detailExpandButton.text="⛶"
        } else {
            val visible=if(showControls) View.VISIBLE else View.GONE
            detailHeader.visibility=visible; detailControls.visibility=visible
            detailInfo.visibility=View.GONE; statusView.visibility=visible; connectBtn.visibility=View.GONE
            detailOverlay.setBackgroundColor(Color.rgb(3,26,61)); detailExpandButton.text="×"
        }"""
new_fullscreen = """        val body = detailOverlay.getChildAt(0) as? LinearLayout
        if(!enabled) {
            detailHeader.visibility=View.VISIBLE; detailControls.visibility=View.VISIBLE
            detailInfo.visibility=View.VISIBLE; statusView.visibility=View.GONE; connectBtn.visibility=View.GONE
            body?.setPadding((18*resources.displayMetrics.density).toInt(),(12*resources.displayMetrics.density).toInt(),(18*resources.displayMetrics.density).toInt(),(12*resources.displayMetrics.density).toInt())
            val density=resources.displayMetrics.density
            val h=maxOf((190*density).toInt(), minOf((resources.displayMetrics.heightPixels*0.48f).toInt(),
                (resources.displayMetrics.widthPixels-(36*density).toInt())*10/16))
            detailViewer.layoutParams=LinearLayout.LayoutParams(-1,h).apply { bottomMargin=(18*density).toInt() }
            detailOverlay.setBackground(GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(Color.rgb(11,62,145),Color.rgb(18,101,197),Color.rgb(67,165,238))))
            detailExpandButton.text="⛶"
        } else {
            val visible=if(showControls) View.VISIBLE else View.GONE
            detailHeader.visibility=visible; detailControls.visibility=visible
            detailInfo.visibility=View.GONE; statusView.visibility=View.GONE; connectBtn.visibility=View.GONE
            body?.setPadding(0,0,0,0)
            detailViewer.layoutParams=LinearLayout.LayoutParams(-1,-1)
            detailOverlay.setBackground(GradientDrawable(GradientDrawable.Orientation.TL_BR,intArrayOf(Color.rgb(11,62,145),Color.rgb(18,101,197),Color.rgb(67,165,238))))
            detailExpandButton.text="×"
        }"""
if old_fullscreen not in s:
    raise SystemExit("Fullscreen preview layout block not found")
s = s.replace(old_fullscreen, new_fullscreen, 1)


# The approved preview header contains only the mark and title; keep OTA action
# available internally but do not add an unapproved header control.
old_header_menu = """        header.addView(View(this), LinearLayout.LayoutParams(0, 1, 1f))
        header.addView(updateBtn, LinearLayout.LayoutParams((42*density).toInt(), (42*density).toInt()))"""
new_header_menu = """        updateBtn.visibility = View.GONE"""
if old_header_menu in s:
    s = s.replace(old_header_menu, new_header_menu, 1)
elif 'updateBtn.visibility = View.GONE' not in s:
    raise SystemExit("Unapproved header update control not found")

s = s.replace('infoRow("Durum","Bağlantı bekleniyor")', 'infoRow("Durum","Önizleme modu")', 1)

# In expanded mode the optional title and controls occupy the same top/bottom
# bands as the approved fullscreen preview, while the video fills the middle.
old_expanded = 'detailViewer.layoutParams=LinearLayout.LayoutParams(-1,-1)'
new_expanded = 'detailViewer.layoutParams=LinearLayout.LayoutParams(-1, if(showControls) (resources.displayMetrics.heightPixels-(150*resources.displayMetrics.density).toInt()).coerceAtLeast((220*resources.displayMetrics.density).toInt()) else -1)'
if old_expanded in s:
    s = s.replace(old_expanded, new_expanded, 1)
elif 'if(showControls) (resources.displayMetrics.heightPixels-' not in s:
    raise SystemExit("Fullscreen viewer sizing anchor missing")

kt.write_text(s, encoding="utf-8")
print("Applied exact preview parity: cloud marks, empty state, lens cards, no extra card actions, and preview-sized detail viewer.")
