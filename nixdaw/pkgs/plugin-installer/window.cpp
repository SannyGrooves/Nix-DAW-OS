// The window "Install Windows plug-ins": tick installers, or all of them, and they run one
// after another. plugins.py does the work; this only shows it.
//
//   nixdaw-plugin-installer                   the window
//   nixdaw-plugin-installer --check           select everything, install, print and quit (tests)
#include <QtCore>
#include <QtWidgets>

#include <cstdio>
#include <functional>

#ifndef PLUGINS_COMMAND
#define PLUGINS_COMMAND "nixdaw-plugins"
#endif

namespace {

class Window : public QWidget {
public:
    Window() {
        setWindowTitle("Install Windows plug-ins");
        resize(680, 620);
        auto *layout = new QVBoxLayout(this);

        auto *lead = new QLabel("Tick the plug-ins you want. Their installers run one after another.");
        lead->setWordWrap(true);
        layout->addWidget(lead);

        auto *row = new QHBoxLayout;
        all = new QCheckBox("Select all");
        count = new QLabel;
        add = new QPushButton("Add files...");
        add->setToolTip("Installers from a USB stick or a download. Pick more than one with Ctrl or Shift.");
        row->addWidget(all);
        row->addWidget(count, 1);
        row->addWidget(add);
        layout->addLayout(row);

        list = new QListWidget;
        list->setSelectionMode(QAbstractItemView::ExtendedSelection);
        layout->addWidget(list, 3);

        target = new QComboBox;
        target->addItem("Linux music programs, such as Ardour (through yabridge)", "linux");
        target->addItem("Windows music programs that run in Wine", "windows");
        auto *form = new QFormLayout;
        form->addRow("Use the plug-ins in", target);
        layout->addLayout(form);

        quiet = new QCheckBox("Install without questions");
        quiet->setChecked(true);
        layout->addWidget(quiet);
        auto *hint = new QLabel("Uses each installer's standard choices and accepts its licence terms for you. "
                                "Some installers show their own window anyway.");
        hint->setWordWrap(true);
        hint->setEnabled(false);
        layout->addWidget(hint);

        bar = new QProgressBar;
        bar->hide();
        layout->addWidget(bar);
        output = new QPlainTextEdit;
        output->setReadOnly(true);
        output->hide();
        layout->addWidget(output, 2);

        auto *buttons = new QHBoxLayout;
        skip = new QPushButton("Skip this one");
        skip->hide();
        start = new QPushButton("Install");
        start->setDefault(true);
        buttons->addStretch(1);
        buttons->addWidget(skip);
        buttons->addWidget(start);
        layout->addLayout(buttons);

        connect(all, &QCheckBox::clicked, this, [this](bool on) {
            all->setTristate(false);
            for (int i = 0; i < list->count(); ++i)
                list->item(i)->setCheckState(on ? Qt::Checked : Qt::Unchecked);
        });
        connect(list, &QListWidget::itemChanged, this, [this] { counted(); });
        connect(target, &QComboBox::currentIndexChanged, this, [this] { mark(); });
        connect(add, &QPushButton::clicked, this, [this] {
            const QStringList files = QFileDialog::getOpenFileNames(
                this, "Add installers", QDir::homePath(), "Windows installers (*.exe *.EXE *.msi *.MSI)");
            for (const QString &file : files)
                put(QFileInfo(file).completeBaseName(), file, {}, true);
            counted();
        });
        connect(start, &QPushButton::clicked, this, [this] { begin(); });
        connect(skip, &QPushButton::clicked, this, [this] {
            if (process)
                process->terminate();
        });
        load();
    }

    void selectAll() { all->click(); }
    void begin() {
        if (working)
            return;
        queue.clear();
        for (int i = 0; i < list->count(); ++i)
            if (list->item(i)->checkState() == Qt::Checked)
                queue << list->item(i);
        if (queue.isEmpty())
            return;
        done = failed = 0;
        total = int(queue.size());
        output->clear();
        output->show();
        bar->setRange(0, total);
        bar->setValue(0);
        bar->show();
        busy(true);
        next();
    }
    QString text() const { return output->toPlainText(); }
    std::function<void()> finished = [] {};

protected:
    void closeEvent(QCloseEvent *event) override {
        if (process && QMessageBox::question(this, windowTitle(), "Stop installing?") != QMessageBox::Yes)
            return event->ignore();
        if (process) {
            queue.clear();
            process->disconnect(this);
            process->terminate();
            process->waitForFinished(5000);
        }
        event->accept();
    }

private:
    void load() {
        QProcess ask;
        ask.start(PLUGINS_COMMAND, {"list"});
        ask.waitForFinished(20000);
        const QJsonObject answer = QJsonDocument::fromJson(ask.readAllStandardOutput()).object();
        if (!answer["yabridge"].toBool())
            target->removeItem(target->findData("linux"));
        for (const QJsonValue &value : answer["installers"].toArray()) {
            QStringList installed;
            for (const QJsonValue &where : value["installed"].toArray())
                installed << where.toString();
            put(value["name"].toString(), value["path"].toString(), installed, false);
        }
        mark();
        counted();
    }
    void put(const QString &name, const QString &path, const QStringList &installed, bool ticked) {
        for (int i = 0; i < list->count(); ++i)
            if (list->item(i)->data(Qt::UserRole).toString() == path)
                return;
        auto *item = new QListWidgetItem(name);
        item->setData(Qt::UserRole, path);
        item->setData(Qt::UserRole + 1, installed);
        item->setData(Qt::UserRole + 2, name);
        item->setToolTip(QFileInfo(path).fileName());
        item->setFlags(Qt::ItemIsEnabled | Qt::ItemIsUserCheckable | Qt::ItemIsSelectable);
        item->setCheckState(ticked ? Qt::Checked : Qt::Unchecked);
        list->addItem(item);
    }
    void mark() {
        for (int i = 0; i < list->count(); ++i) {
            QListWidgetItem *item = list->item(i);
            const bool there = item->data(Qt::UserRole + 1).toStringList().contains(target->currentData().toString());
            item->setText(item->data(Qt::UserRole + 2).toString() + (there ? "  (installed)" : ""));
        }
    }
    void counted() {
        int ticked = 0;
        for (int i = 0; i < list->count(); ++i)
            ticked += list->item(i)->checkState() == Qt::Checked;
        const bool some = ticked > 0 && ticked < list->count();
        all->setTristate(some);
        all->setCheckState(some ? Qt::PartiallyChecked : ticked ? Qt::Checked : Qt::Unchecked);
        all->setEnabled(list->count() > 0 && !working);
        count->setText(list->count() ? QString("%1 of %2 selected").arg(ticked).arg(list->count())
                                     : "No installers on this image. Use Add files.");
        start->setEnabled(ticked > 0 && !working);
    }
    void busy(bool on) {
        working = on;
        for (QWidget *w : std::initializer_list<QWidget *>{all, add, list, target, quiet, start})
            w->setEnabled(!on);
        skip->setVisible(on);
    }
    void run(const QStringList &arguments, std::function<void(bool)> then) {
        process = new QProcess(this);
        process->setProcessChannelMode(QProcess::MergedChannels);
        connect(process, &QProcess::readyRead, this, [this] {
            const QString text = QString::fromUtf8(process->readAll()).trimmed();
            if (!text.isEmpty())
                output->appendPlainText(text);
        });
        auto over = [this, then](bool ok) {
            process->deleteLater();
            process = nullptr;
            then(ok);
        };
        connect(process, &QProcess::finished, this,
                [over](int code, QProcess::ExitStatus status) { over(status == QProcess::NormalExit && code == 0); });
        connect(process, &QProcess::errorOccurred, this, [this, over](QProcess::ProcessError error) {
            if (error == QProcess::FailedToStart) {
                output->appendPlainText("nixdaw-plugins could not start.");
                over(false);
            }
        });
        process->start(PLUGINS_COMMAND, arguments);
    }
    void next() {
        const QString where = target->currentData().toString();
        if (queue.isEmpty()) {
            skip->hide();
            run({"sync", "--for", where}, [this](bool ok) {
                output->appendPlainText(QString("%1 of %2 installed.").arg(total - failed).arg(total));
                if (!ok)
                    output->appendPlainText("yabridge could not be updated. The lines above say why.");
                busy(false);
                mark();
                counted();
                finished();
            });
            return;
        }
        QListWidgetItem *item = queue.takeFirst();
        list->scrollToItem(item);
        QStringList arguments{"install", item->data(Qt::UserRole).toString(), "--no-sync", "--for", where};
        if (!quiet->isChecked())
            arguments << "--ask";
        run(arguments, [this, item, where](bool ok) {
            bar->setValue(++done);
            if (ok) {
                QStringList installed = item->data(Qt::UserRole + 1).toStringList();
                if (!installed.contains(where))
                    installed << where;
                item->setData(Qt::UserRole + 1, installed);
                item->setCheckState(Qt::Unchecked);  // what stays ticked can be tried again
            } else {
                ++failed;
                output->appendPlainText(item->data(Qt::UserRole + 2).toString() + ": not installed.");
            }
            next();
        });
    }

    QCheckBox *all, *quiet;
    QLabel *count;
    QPushButton *add, *start, *skip;
    QListWidget *list;
    QComboBox *target;
    QProgressBar *bar;
    QPlainTextEdit *output;
    QProcess *process = nullptr;
    QList<QListWidgetItem *> queue;
    bool working = false;
    int done = 0, failed = 0, total = 0;
};

}  // namespace

int main(int argc, char **argv) {
    QApplication app(argc, argv);
    app.setApplicationName("nixdaw-plugin-installer");
    app.setDesktopFileName("nixdaw-plugin-installer");
    Window window;
    if (app.arguments().contains("--check")) {
        window.finished = [&] {
            std::printf("%s\n", qPrintable(window.text()));
            app.quit();
        };
        QTimer::singleShot(0, &window, [&] {
            window.selectAll();
            window.begin();
        });
    }
    window.show();
    return app.exec();
}
