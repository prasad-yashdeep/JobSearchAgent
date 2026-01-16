"""Tests for scoring functions."""

import pytest
from job_search_agent.tools.scoring import (
    _calculate_relevance_score_impl as calculate_relevance_score,
    _calculate_priority_score_impl as calculate_priority_score,
)


class TestRelevanceScoring:
    """Tests for the relevance scoring function."""

    def test_perfect_title_and_skill_match(self):
        """Test scoring with perfect title and skill match."""
        result = calculate_relevance_score(
            job_title="AI Engineer",
            job_description="Looking for an AI Engineer with PyTorch and TensorFlow experience.",
            required_skills=["Python", "PyTorch", "TensorFlow", "Machine Learning"],
            user_skills=["Python", "PyTorch", "TensorFlow", "Machine Learning", "Deep Learning"],
            user_target_roles=["AI Engineer", "ML Engineer"],
        )
        assert result >= 0.8, f"Expected score >= 0.8, got {result}"

    def test_partial_match(self):
        """Test scoring with partial skill match."""
        result = calculate_relevance_score(
            job_title="Backend Engineer",
            job_description="Build APIs with Python and FastAPI.",
            required_skills=["Python", "FastAPI", "SQL", "Redis"],
            user_skills=["Python", "PyTorch", "TensorFlow"],
            user_target_roles=["AI Engineer"],
        )
        assert 0.1 <= result <= 0.5, f"Expected score between 0.1-0.5, got {result}"

    def test_no_match(self):
        """Test scoring with no skill match."""
        result = calculate_relevance_score(
            job_title="Marketing Manager",
            job_description="Lead marketing campaigns and brand strategy.",
            required_skills=["Marketing", "SEO", "Content Writing"],
            user_skills=["Python", "PyTorch", "TensorFlow"],
            user_target_roles=["AI Engineer"],
        )
        assert result < 0.3, f"Expected score < 0.3, got {result}"

    def test_ml_keywords_in_description(self):
        """Test that ML keywords in description boost score."""
        result = calculate_relevance_score(
            job_title="Software Engineer",
            job_description="Work on deep learning models, NLP, and computer vision projects using PyTorch.",
            required_skills=["Python", "SQL"],
            user_skills=["Python", "PyTorch"],
            user_target_roles=["Software Engineer"],
        )
        # Should have keyword bonus from description
        assert result >= 0.5, f"Expected score >= 0.5 due to keywords, got {result}"

    def test_empty_skills(self):
        """Test handling of empty skill lists."""
        result = calculate_relevance_score(
            job_title="AI Engineer",
            job_description="Join our AI team.",
            required_skills=[],
            user_skills=["Python", "PyTorch"],
            user_target_roles=["AI Engineer"],
        )
        # Should still have title match
        assert result >= 0.3, f"Expected score >= 0.3 for title match, got {result}"


class TestPriorityScoring:
    """Tests for the priority scoring function."""

    def test_new_low_competition_with_connection(self):
        """Test high priority for new posts with low competition and connection."""
        result = calculate_priority_score(
            relevance_score=0.9,
            post_age_days=1,
            num_comments=3,
            num_applicants=10,
            recruiter_active=True,
            has_connection=True,
        )
        # Should be very high priority
        assert result >= 140, f"Expected score >= 140, got {result}"

    def test_old_high_competition(self):
        """Test low priority for old posts with high competition."""
        result = calculate_priority_score(
            relevance_score=0.5,
            post_age_days=6,
            num_comments=100,
            num_applicants=500,
            recruiter_active=False,
            has_connection=False,
        )
        # Should be low priority
        assert result <= 70, f"Expected score <= 70, got {result}"

    def test_recency_bonus(self):
        """Test that newer posts get higher scores."""
        new_post = calculate_priority_score(
            relevance_score=0.7,
            post_age_days=0,
            num_comments=10,
            num_applicants=None,
            recruiter_active=False,
            has_connection=False,
        )
        old_post = calculate_priority_score(
            relevance_score=0.7,
            post_age_days=5,
            num_comments=10,
            num_applicants=None,
            recruiter_active=False,
            has_connection=False,
        )
        assert new_post > old_post, f"New post ({new_post}) should score higher than old post ({old_post})"

    def test_connection_bonus(self):
        """Test that having a connection boosts score."""
        with_connection = calculate_priority_score(
            relevance_score=0.7,
            post_age_days=3,
            num_comments=10,
            num_applicants=None,
            recruiter_active=False,
            has_connection=True,
        )
        without_connection = calculate_priority_score(
            relevance_score=0.7,
            post_age_days=3,
            num_comments=10,
            num_applicants=None,
            recruiter_active=False,
            has_connection=False,
        )
        assert with_connection > without_connection
        assert with_connection - without_connection == 15  # Connection bonus is 15

    def test_active_recruiter_bonus(self):
        """Test that active recruiter status boosts score."""
        active = calculate_priority_score(
            relevance_score=0.7,
            post_age_days=3,
            num_comments=10,
            num_applicants=None,
            recruiter_active=True,
            has_connection=False,
        )
        inactive = calculate_priority_score(
            relevance_score=0.7,
            post_age_days=3,
            num_comments=10,
            num_applicants=None,
            recruiter_active=False,
            has_connection=False,
        )
        assert active > inactive
        assert active - inactive == 10  # Active recruiter bonus is 10

    def test_low_competition_bonus(self):
        """Test that low comment count boosts score."""
        low_comments = calculate_priority_score(
            relevance_score=0.7,
            post_age_days=3,
            num_comments=3,
            num_applicants=None,
            recruiter_active=False,
            has_connection=False,
        )
        high_comments = calculate_priority_score(
            relevance_score=0.7,
            post_age_days=3,
            num_comments=50,
            num_applicants=None,
            recruiter_active=False,
            has_connection=False,
        )
        assert low_comments > high_comments


class TestScoringEdgeCases:
    """Test edge cases in scoring functions."""

    def test_relevance_score_bounds(self):
        """Test that relevance score stays within 0-1 bounds."""
        result = calculate_relevance_score(
            job_title="AI Engineer Machine Learning Deep Learning NLP",
            job_description="AI ML DL NLP Computer Vision PyTorch TensorFlow transformers neural networks",
            required_skills=["Python", "PyTorch", "TensorFlow", "Kubernetes", "Docker"],
            user_skills=["Python", "PyTorch", "TensorFlow", "Kubernetes", "Docker", "AWS"],
            user_target_roles=["AI Engineer", "ML Engineer", "Deep Learning Engineer"],
        )
        assert 0.0 <= result <= 1.0, f"Score {result} outside bounds [0, 1]"

    def test_priority_score_positive(self):
        """Test that priority score is always positive."""
        result = calculate_priority_score(
            relevance_score=0.1,
            post_age_days=7,
            num_comments=200,
            num_applicants=1000,
            recruiter_active=False,
            has_connection=False,
        )
        assert result >= 0, f"Priority score should be positive, got {result}"
