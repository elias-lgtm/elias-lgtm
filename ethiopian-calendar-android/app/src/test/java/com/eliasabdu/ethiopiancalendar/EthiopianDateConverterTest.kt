package com.eliasabdu.ethiopiancalendar

import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.LocalDate

class EthiopianDateConverterTest {
    @Test
    fun convertsKnownEthiopianNewYear() {
        val result = EthiopianDateConverter.toEthiopian(LocalDate.of(2025, 9, 11))
        assertEquals(EthiopianDate(2018, 1, 1), result)
    }

    @Test
    fun convertsKnownGregorianJanuaryDate() {
        val result = EthiopianDateConverter.toEthiopian(LocalDate.of(2026, 1, 1))
        assertEquals(EthiopianDate(2018, 4, 23), result)
    }

    @Test
    fun recognizesSixDayPagumeInLeapYears() {
        assertEquals(6, EthiopianDateConverter.daysInMonth(2019, 13))
        assertEquals(5, EthiopianDateConverter.daysInMonth(2018, 13))
    }

    @Test
    fun roundTripsGregorianDate() {
        val original = LocalDate.of(2026, 12, 3)
        assertEquals(original, EthiopianDateConverter.toGregorian(EthiopianDateConverter.toEthiopian(original)))
    }

    @Test
    fun rejectsInvalidPagumeDay() {
        assertThrows(IllegalArgumentException::class.java) {
            EthiopianDateConverter.toGregorian(EthiopianDate(2018, 13, 6))
        }
    }
}
