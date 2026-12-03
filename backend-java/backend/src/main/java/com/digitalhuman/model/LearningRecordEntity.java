package com.digitalhuman.model;

import jakarta.persistence.*;
import lombok.Getter;
import lombok.Setter;

import java.time.OffsetDateTime;
import java.util.UUID;

@Entity
@Table(name = "learning_records")
@Getter
@Setter
public class LearningRecordEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(columnDefinition = "char(36)")
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "user_id", columnDefinition = "char(36)")
    private UserEntity user;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "section_id", columnDefinition = "char(36)")
    private CourseSectionEntity section;

    @Column(nullable = false)
    private double progress;

    @Column(nullable = false)
    private boolean completed;

    @Column(nullable = false)
    private OffsetDateTime updatedAt;
}

