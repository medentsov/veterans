#pragma once

#include <QCalendarWidget>
#include <QDate>
#include <QDateEdit>
#include <QEvent>

/// Поле даты посещения с пустым значением «—».
///
/// Минимальная дата служит маркером «не задано» и показывает спецтекст.
/// Обычный `QDateEdit` открывает календарь на этой дате — январе 1900 года,
/// из-за чего выбрать нормальную дату было почти невозможно. Здесь календарь
/// при открытии пустого поля переводится на текущий месяц.
class VisitDateEdit : public QDateEdit
{
public:
    explicit VisitDateEdit(QWidget *parent = nullptr)
        : QDateEdit(parent)
    {
        setCalendarPopup(true);
        setMinimumDate(emptyDate());
        setSpecialValueText(QStringLiteral("—"));
        setDate(emptyDate());

        if (QCalendarWidget *calendar = calendarWidget())
            calendar->installEventFilter(this);
    }

    /// Настоящая дата; невалидная, если поле пустое.
    QDate value() const { return isEmpty() ? QDate() : date(); }

    bool isEmpty() const { return date() == emptyDate(); }

    void setValue(const QDate &value)
    {
        setDate(value.isValid() ? value : emptyDate());
    }

    void clearDate() { setDate(emptyDate()); }

    /// Дата-маркер пустого значения.
    static QDate emptyDate() { return QDate(1900, 1, 1); }

protected:
    bool eventFilter(QObject *watched, QEvent *event) override
    {
        if (event->type() == QEvent::Show && watched == calendarWidget()
            && isEmpty()) {
            const QDate today = QDate::currentDate();
            calendarWidget()->setCurrentPage(today.year(), today.month());
        }
        return QDateEdit::eventFilter(watched, event);
    }
};
