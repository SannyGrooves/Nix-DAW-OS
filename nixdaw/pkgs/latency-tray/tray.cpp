// The Latency Checker's system tray icon.
//
// It does nothing in the background: it reads the counters and the last report only while its
// menu is open, so that a tool for finding audio delays does not add to them.
//
//   nixdaw-latency-tray                      show the icon
//   nixdaw-latency-tray --status [...]       print what the menu would say (used by the tests)
#include <QtCore>
#include <QtDBus>
#include <QtWidgets>

#include <cstdio>

#ifndef REPORT_COMMAND
#define REPORT_COMMAND "nixdaw-latency-report"
#endif

namespace {

struct Options {
    QString proc = "/proc";
    QString reports = QDir::homePath() + "/latency-reports";
    int interval = 1000;
};

// Every count in /proc/softirqs or /proc/interrupts added up.
quint64 total(const QString &path) {
    QFile file(path);
    if (!file.open(QIODevice::ReadOnly))
        return 0;
    const QStringList lines = QString::fromUtf8(file.readAll()).split('\n', Qt::SkipEmptyParts);
    if (lines.isEmpty())
        return 0;
    const qsizetype cores = lines.first().simplified().split(' ').size();
    quint64 sum = 0;
    for (const QString &line : lines.mid(1)) {
        const QStringList fields = line.simplified().split(' ');
        if (fields.size() < cores + 1)
            continue;  // totals such as ERR have one column only
        for (qsizetype core = 1; core <= cores; ++core)
            sum += fields.at(core).toULongLong();
    }
    return sum;
}

struct Counters {
    quint64 softirqs = 0, interrupts = 0;
    static Counters read(const QString &proc) {
        return {total(proc + "/softirqs"), total(proc + "/interrupts")};
    }
};

QString rateLine(const Counters &before, const Counters &after, int milliseconds) {
    const double seconds = milliseconds / 1000.0;
    return QString("Softirqs: %1 per second, interrupts %2 per second")
        .arg(qRound64((after.softirqs - before.softirqs) / seconds))
        .arg(qRound64((after.interrupts - before.interrupts) / seconds));
}

struct LastReport {
    QString summary = "Last check: none yet";
    QString culprit;  // empty when there is nothing to name
    QString page;
};

// The newest check that finished, which is the newest one with a page.
LastReport lastReport(const QString &folder) {
    LastReport last;
    const QStringList pages = QDir(folder).entryList({"*.html"}, QDir::Files, QDir::Name);
    if (pages.isEmpty())
        return last;
    last.page = folder + "/" + pages.last();
    QFile file(folder + "/" + QFileInfo(pages.last()).completeBaseName() + ".json");
    if (!file.open(QIODevice::ReadOnly))
        return last;
    const QJsonObject data = QJsonDocument::fromJson(file.readAll()).object();
    last.summary = QString("Last check: %1 at %2 ms (%3)")
                       .arg(data["verdict"].toString())
                       .arg(data["audio"].toObject()["buffer_ms"].toDouble())
                       .arg(data["when"].toString());

    const QJsonObject dpc = data["dpc"].toObject();
    QStringList names;
    const QString thread = dpc["top"].toObject()["thread"].toString();
    if (!thread.isEmpty())
        names << "thread " + thread;
    for (const QJsonValue &source : dpc["sources"].toArray()) {
        // Timers and ordinary threads queue DPCs too; dpc.py marks the drivers.
        const QJsonObject cause = source.toObject();
        if (cause["driver"].toBool()) {
            names << "driver " + cause["name"].toString();
            break;
        }
    }
    if (!names.isEmpty())
        last.culprit = "Most DPCs: " + names.join(", ");
    return last;
}

int printStatus(int argc, char **argv, const Options &options) {
    QCoreApplication app(argc, argv);
    const Counters before = Counters::read(options.proc);
    QThread::msleep(options.interval);
    const LastReport last = lastReport(options.reports);
    QTextStream out(stdout);
    out << rateLine(before, Counters::read(options.proc), options.interval) << '\n'
        << last.summary << '\n';
    if (!last.culprit.isEmpty())
        out << last.culprit << '\n';
    out << "page=" << last.page << '\n';
    return 0;
}

QIcon trayIcon() {
    const QIcon themed = QIcon::fromTheme("utilities-system-monitor");
    if (!themed.isNull())
        return themed;
    QPixmap picture(64, 64);
    picture.fill(Qt::transparent);
    QPainter painter(&picture);
    painter.setPen(QPen(QColor("#3b8cff"), 6, Qt::SolidLine, Qt::RoundCap));
    const int heights[] = {10, 26, 46, 30, 14};
    for (int i = 0; i < 5; ++i)
        painter.drawLine(10 + 11 * i, 32 - heights[i] / 2, 10 + 11 * i, 32 + heights[i] / 2);
    painter.end();
    return QIcon(picture);
}

// Qt looks for a tray once, when the icon is made. On a slow start the desktop's tray is
// not there yet, and the icon would stay away for the whole session.
void waitForTray() {
    const QString watcher = "org.kde.StatusNotifierWatcher";
    QDBusConnectionInterface *bus = QDBusConnection::sessionBus().interface();
    for (int second = 0; bus && second < 300 && !bus->isServiceRegistered(watcher); ++second)
        QThread::sleep(1);
}

int showTray(int argc, char **argv, const Options &options) {
    QApplication app(argc, argv);
    app.setApplicationName("nixdaw-latency-tray");
    app.setDesktopFileName("nixdaw-latency-checker");
    app.setQuitOnLastWindowClosed(false);

    waitForTray();
    QSystemTrayIcon tray(trayIcon());
    tray.setToolTip("Latency Checker");

    QMenu menu;
    QAction *rate = menu.addAction("Softirqs: measuring ...");
    QAction *summary = menu.addAction(QString());
    QAction *culprit = menu.addAction(QString());
    for (QAction *information : {rate, summary, culprit})
        information->setEnabled(false);
    menu.addSeparator();
    QAction *check = menu.addAction("Check latency now");
    QAction *open = menu.addAction("Open last report");
    menu.addSeparator();
    QAction *quit = menu.addAction("Quit");

    auto refresh = [&] {
        const LastReport last = lastReport(options.reports);
        summary->setText(last.summary);
        culprit->setText(last.culprit);
        culprit->setVisible(!last.culprit.isEmpty());
        open->setEnabled(!last.page.isEmpty());
    };
    QObject::connect(&menu, &QMenu::aboutToShow, &menu, [&] {
        refresh();
        rate->setText("Softirqs: measuring ...");
        const Counters before = Counters::read(options.proc);
        QTimer::singleShot(options.interval, &menu, [&, before] {
            rate->setText(rateLine(before, Counters::read(options.proc), options.interval));
        });
    });

    auto runCheck = [] {
        // A terminal, because the check asks for sudo and shows its progress.
        QStringList words{TERMINAL, REPORT_COMMAND};
        QProcess::startDetached(words.takeFirst(), words);
    };
    QObject::connect(check, &QAction::triggered, &app, runCheck);
    QObject::connect(&tray, &QSystemTrayIcon::activated, &app, [&](QSystemTrayIcon::ActivationReason reason) {
        if (reason == QSystemTrayIcon::Trigger)
            runCheck();
    });
    QObject::connect(open, &QAction::triggered, &app, [&] {
        QProcess::startDetached("xdg-open", {lastReport(options.reports).page});
    });
    QObject::connect(quit, &QAction::triggered, &app, &QCoreApplication::quit);

    refresh();
    tray.setContextMenu(&menu);
    tray.show();
    return app.exec();
}

}  // namespace

int main(int argc, char **argv) {
    Options options;
    bool status = false;
    for (int i = 1; i < argc; ++i) {
        const QString argument = argv[i];
        const bool more = i + 1 < argc;
        if (argument == "--status")
            status = true;
        else if (argument == "--proc" && more)
            options.proc = argv[++i];
        else if (argument == "--reports" && more)
            options.reports = argv[++i];
        else if (argument == "--interval" && more)
            options.interval = qMax(1, QString(argv[++i]).toInt());
        else {
            std::fprintf(stderr, "usage: nixdaw-latency-tray [--status]\n");
            return 2;
        }
    }
    return status ? printStatus(argc, argv, options) : showTray(argc, argv, options);
}
