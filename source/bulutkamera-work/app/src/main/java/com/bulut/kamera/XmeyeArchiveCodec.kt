package com.bulut.kamera

import com.basic.G
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Locale
import java.util.TimeZone

/** Device wall-clock dates; the DVR's timezone is not assumed to match the phone's. */
internal object XmeyeArchiveDate {
    fun parseDay(value: String): IntArray? {
        if (!Regex("[0-9]{4}-[0-9]{2}-[0-9]{2}").matches(value)) return null
        val parts = value.split("-").map { it.toInt() }
        if (parts[0] !in 2000..2099) return null
        val cal = Calendar.getInstance(TimeZone.getTimeZone("UTC")).apply {
            isLenient = false
            clear()
            set(parts[0], parts[1] - 1, parts[2], 0, 0, 0)
        }
        return runCatching { cal.timeInMillis; parts.toIntArray() }.getOrNull()
    }

    fun today(): String = SimpleDateFormat("yyyy-MM-dd", Locale.US).format(java.util.Date())

    fun stamp(year: Int, month: Int, day: Int, hour: Int, minute: Int, second: Int): String? {
        val date = String.format(Locale.US, "%04d-%02d-%02d", year, month, day)
        if (parseDay(date) == null || hour !in 0..23 || minute !in 0..59 || second !in 0..59) return null
        return String.format(Locale.US, "%s %02d:%02d:%02d", date, hour, minute, second)
    }

    fun validPayload(count: Int, size: Int, bytes: Int): Boolean =
        count in 1..128 && size in 1..1024 && bytes in (count * size)..(128 * 1024)
}

/** SDK's own structure serializer, not an assumed ARM32/ARM64 byte layout. */
internal object XmeyeArchiveCodec {
    private const val PREFIX = "com.lib.sdk.struct."
    const val MAX_FILES = 128
    const val MAX_PAYLOAD = 128 * 1024
    data class Clip(val channel: Int, val start: String, val end: String, val raw: ByteArray)
    data class SearchResult(val clips: List<Clip>, val limitReached: Boolean, val rejected: Int)

    private fun instance(name: String): Any = Class.forName(PREFIX + name).getConstructor().newInstance()
    private fun setInt(obj: Any, name: String, value: Int) = obj.javaClass.getField(name).setInt(obj, value)
    private fun getInt(obj: Any, name: String) = obj.javaClass.getField(name).getInt(obj)
    private fun field(obj: Any, name: String): Any = obj.javaClass.getField(name).get(obj)
        ?: error("Missing SDK field")

    fun query(channel: Int, day: IntArray): ByteArray {
        require(channel in 0..31 && day.size == 3)
        val info = instance("H264_DVR_FINDINFO")
        setInt(info, "st_0_nChannelN0", channel)
        setInt(info, "st_1_nFileType", 0) // SDK_RECORD_ALL, legacy file type
        setInt(info, "st_6_StreamType", 0) // recorded main stream
        fun time(name: String, hour: Int, minute: Int, second: Int) {
            val value = field(info, name)
            setInt(value, "st_0_dwYear", day[0])
            setInt(value, "st_1_dwMonth", day[1])
            setInt(value, "st_2_dwDay", day[2])
            setInt(value, "st_3_dwHour", hour)
            setInt(value, "st_4_dwMinute", minute)
            setInt(value, "st_5_dwSecond", second)
        }
        time("st_2_startTime", 0, 0, 0)
        time("st_3_endTime", 23, 59, 59)
        return G.ObjToBytes(info).also { require(it.size in 1..1024) }
    }

    private fun stamp(obj: Any): String? = XmeyeArchiveDate.stamp(
        getInt(obj, "st_0_year"), getInt(obj, "st_1_month"), getInt(obj, "st_2_day"),
        getInt(obj, "st_4_hour"), getInt(obj, "st_5_minute"), getInt(obj, "st_6_second")
    )

    fun decode(channel: Int, day: String, count: Int, payload: ByteArray?): SearchResult {
        if (count == 0) return SearchResult(emptyList(), false, 0)
        val template = instance("H264_DVR_FILE_DATA")
        val stride = (G::class.java.getMethod("Sizeof", Any::class.java).invoke(null, template) as Number).toInt()
        require(payload != null && XmeyeArchiveDate.validPayload(count, stride, payload.size))
        val clips = ArrayList<Clip>(count)
        repeat(count) { index ->
            val raw = payload.copyOfRange(index * stride, (index + 1) * stride)
            val item = instance("H264_DVR_FILE_DATA")
            val decoded = G::class.java.getMethod("BytesToObj", Any::class.java, ByteArray::class.java)
                .invoke(null, item, raw)
            if (decoded is Number && decoded.toInt() < 0) return@repeat
            val start = stamp(field(item, "st_3_beginTime")) ?: return@repeat
            val end = stamp(field(item, "st_4_endTime")) ?: return@repeat
            if (getInt(item, "st_0_ch") == channel && start <= end &&
                start <= "$day 23:59:59" && end >= "$day 00:00:00") {
                clips.add(Clip(channel, start, end, raw))
            }
        }
        return SearchResult(clips.sortedBy { it.start }, count == MAX_FILES, count - clips.size)
    }
}
