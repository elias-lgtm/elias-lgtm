package com.eliasabdu.infantimmunization

import com.google.firebase.firestore.FieldValue
import com.google.firebase.firestore.FirebaseFirestore
import com.google.firebase.firestore.ListenerRegistration
import java.util.UUID

data class ChildRecord(
    val id: String,
    val name: String,
    val dateOfBirth: String
)

data class ImmunizationRecord(
    val id: String,
    val vaccineName: String,
    val doseLabel: String,
    val dateAdministered: String,
    val healthFacility: String,
    val nextAppointmentDate: String?
)

data class ScheduleTemplate(
    val id: String,
    val vaccineName: String,
    val doseLabel: String,
    val recommendedAgeDays: Long,
    val note: String
)

class ImmunizationRepository(
    private val db: FirebaseFirestore = FirebaseFirestore.getInstance()
) {
    private fun children(uid: String) =
        db.collection("users").document(uid).collection("children")

    fun listenChildren(
        uid: String,
        onData: (List<ChildRecord>) -> Unit,
        onError: (Exception) -> Unit
    ): ListenerRegistration {
        return children(uid).addSnapshotListener { snapshot, error ->
            if (error != null) {
                onError(error)
                return@addSnapshotListener
            }
            onData(
                snapshot?.documents.orEmpty().map { doc ->
                    ChildRecord(
                        id = doc.id,
                        name = doc.getString("name").orEmpty(),
                        dateOfBirth = doc.getString("dateOfBirth").orEmpty()
                    )
                }.sortedBy { it.name.lowercase() }
            )
        }
    }

    fun addChild(
        uid: String,
        name: String,
        dateOfBirth: String,
        onComplete: (Exception?) -> Unit
    ) {
        val cleanName = name.trim()
        if (cleanName.isEmpty()) {
            onComplete(IllegalArgumentException("Child name is required."))
            return
        }
        children(uid).add(
            mapOf(
                "name" to cleanName,
                "dateOfBirth" to dateOfBirth,
                "guardianUid" to uid,
                "createdAt" to FieldValue.serverTimestamp()
            )
        ).addOnSuccessListener { onComplete(null) }
            .addOnFailureListener { onComplete(it) }
    }

    fun listenImmunizations(
        uid: String,
        childId: String,
        onData: (List<ImmunizationRecord>) -> Unit,
        onError: (Exception) -> Unit
    ): ListenerRegistration {
        return children(uid).document(childId)
            .collection("immunizations")
            .addSnapshotListener { snapshot, error ->
                if (error != null) {
                    onError(error)
                    return@addSnapshotListener
                }
                onData(
                    snapshot?.documents.orEmpty().map { doc ->
                        ImmunizationRecord(
                            id = doc.id,
                            vaccineName = doc.getString("vaccineName").orEmpty(),
                            doseLabel = doc.getString("doseLabel").orEmpty(),
                            dateAdministered = doc.getString("dateAdministered").orEmpty(),
                            healthFacility = doc.getString("healthFacility").orEmpty(),
                            nextAppointmentDate = doc.getString("nextAppointmentDate")
                        )
                    }.sortedByDescending { it.dateAdministered }
                )
            }
    }

    fun addImmunization(
        uid: String,
        childId: String,
        vaccineName: String,
        doseLabel: String,
        dateAdministered: String,
        healthFacility: String,
        nextAppointmentDate: String,
        onComplete: (Exception?) -> Unit
    ) {
        val cleanVaccine = vaccineName.trim()
        val cleanDose = doseLabel.trim()
        if (cleanVaccine.isEmpty() || cleanDose.isEmpty() || dateAdministered.isBlank()) {
            onComplete(IllegalArgumentException("Vaccine, dose, and administration date are required."))
            return
        }

        val recordId = UUID.randomUUID().toString()
        val record = mapOf(
            "vaccineName" to cleanVaccine,
            "doseLabel" to cleanDose,
            "dateAdministered" to dateAdministered.trim(),
            "healthFacility" to healthFacility.trim(),
            "nextAppointmentDate" to nextAppointmentDate.trim().ifEmpty { null },
            "recordedBy" to uid,
            "createdAt" to FieldValue.serverTimestamp()
        )

        val childRef = children(uid).document(childId)
        val batch = db.batch()
        batch.set(childRef.collection("immunizations").document(recordId), record)

        if (nextAppointmentDate.isNotBlank()) {
            val appointmentId = UUID.randomUUID().toString()
            batch.set(
                childRef.collection("appointments").document(appointmentId),
                mapOf(
                    "date" to nextAppointmentDate.trim(),
                    "title" to "$cleanVaccine — $cleanDose follow-up",
                    "status" to "scheduled",
                    "sourceRecordId" to recordId,
                    "createdAt" to FieldValue.serverTimestamp()
                )
            )
        }

        batch.commit().addOnSuccessListener { onComplete(null) }
            .addOnFailureListener { onComplete(it) }
    }

    fun listenScheduleTemplates(
        onData: (List<ScheduleTemplate>) -> Unit,
        onError: (Exception) -> Unit
    ): ListenerRegistration {
        return db.collection("vaccineScheduleTemplates")
            .whereEqualTo("active", true)
            .addSnapshotListener { snapshot, error ->
                if (error != null) {
                    onError(error)
                    return@addSnapshotListener
                }
                onData(
                    snapshot?.documents.orEmpty().mapNotNull { doc ->
                        val age = doc.getLong("recommendedAgeDays") ?: return@mapNotNull null
                        ScheduleTemplate(
                            id = doc.id,
                            vaccineName = doc.getString("vaccineName").orEmpty(),
                            doseLabel = doc.getString("doseLabel").orEmpty(),
                            recommendedAgeDays = age,
                            note = doc.getString("note").orEmpty()
                        )
                    }.sortedBy { it.recommendedAgeDays }
                )
            }
    }
}
