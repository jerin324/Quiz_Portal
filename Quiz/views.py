from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render

from .forms import LoginForm, ParticipantForm, RegistrationForm
from .models import Option, Participant, Quiz, QuizAttempt


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    form = RegistrationForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, 'Registration successful. Please complete your participant profile.')
        return redirect('participant_profile')

    return render(request, 'Quiz/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    form = LoginForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        username_or_email = form.cleaned_data['username_or_email']
        password = form.cleaned_data['password']
        username = username_or_email

        user_by_email = User.objects.filter(email__iexact=username_or_email).first()
        if user_by_email:
            username = user_by_email.username

        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('dashboard')
        form.add_error(None, 'Invalid username/email or password.')

    return render(request, 'Quiz/login.html', {'form': form})


def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def participant_profile(request):
    participant = getattr(request.user, 'participant', None)
    form = ParticipantForm(request.POST or None, instance=participant)

    if request.method == 'POST' and form.is_valid():
        profile = form.save(commit=False)
        profile.user = request.user
        profile.save()
        messages.success(request, 'Participant information saved.')
        return redirect('dashboard')

    return render(request, 'Quiz/participant_form.html', {'form': form})


@login_required
def dashboard(request):
    participant = getattr(request.user, 'participant', None)
    if not participant:
        return redirect('participant_profile')

    quizzes = Quiz.objects.prefetch_related('questions')

    return render(request, 'Quiz/dashboard.html', {
        'participant': participant,
        'quizzes': quizzes,
    })


@login_required
def take_quiz(request, quiz_id):
    participant = getattr(request.user, 'participant', None)
    if not participant:
        return redirect('participant_profile')

    quiz = get_object_or_404(Quiz, pk=quiz_id)
    questions = list(quiz.questions.prefetch_related('options').order_by('?'))

    if request.method == 'POST':
        score = 0
        total_questions = quiz.questions.count()

        for question in quiz.questions.all():
            selected_option_id = request.POST.get(f'question_{question.id}')
            if not selected_option_id:
                continue

            is_correct = Option.objects.filter(
                id=selected_option_id,
                question=question,
                is_correct=True,
            ).exists()
            if is_correct:
                score += 1

        attempt = QuizAttempt.objects.create(
            participant=participant,
            quiz=quiz,
            score=score,
            total_questions=total_questions,
        )
        return redirect('result', attempt_id=attempt.id)

    question_blocks = []
    for question in questions:
        question_blocks.append({
            'question': question,
            'options': list(question.options.order_by('?')),
        })

    return render(request, 'Quiz/take_quiz.html', {
        'quiz': quiz,
        'question_blocks': question_blocks,
    })


@login_required
def result(request, attempt_id):
    attempt = get_object_or_404(
        QuizAttempt.objects.select_related('participant', 'quiz'),
        pk=attempt_id,
        participant__user=request.user,
    )
    leaderboard = list(
        QuizAttempt.objects.filter(quiz=attempt.quiz)
        .select_related('participant')
        .order_by('-score', 'submitted_at')
    )
    position = next(
        (index for index, item in enumerate(leaderboard, start=1) if item.id == attempt.id),
        None,
    )

    return render(request, 'Quiz/result.html', {
        'attempt': attempt,
        'position': position,
        'leaderboard': leaderboard[:10],
    })
